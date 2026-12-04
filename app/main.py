import os
from contextlib import contextmanager
from datetime import timezone
from typing import Annotated

import pymysql
from fastapi import FastAPI, HTTPException, Path, Response
from fastapi.responses import RedirectResponse
from pydantic import AwareDatetime, BaseModel, EmailStr, Field, StringConstraints, model_validator
from pymysql.cursors import DictCursor

app = FastAPI(title="EduConnect", description="Projeto de Banco de Dados 1", redoc_url=None)
MAX_ID = 4_294_967_295
Id = Annotated[int, Path(ge=1, le=MAX_ID)]
Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class ParticipanteNovo(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{"nome": "Ana Silva", "email": "ana@example.com"}]}}

    nome: Nome
    email: EmailStr = Field(max_length=254)


class EventoNovo(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{
        "titulo": "Workshop de SQL", "inicio": "2027-02-05T19:00:00-03:00",
        "fim": "2027-02-05T20:30:00-03:00", "capacidade": 1,
    }]}}

    titulo: Titulo
    inicio: AwareDatetime
    fim: AwareDatetime
    capacidade: int = Field(strict=True, ge=1, le=MAX_ID)

    @model_validator(mode="after")
    def validar_periodo(self):
        mensagem = "O período deve ser representável no MySQL e o fim deve ser posterior ao início."
        try:
            inicio = self.inicio.astimezone(timezone.utc)
            fim = self.fim.astimezone(timezone.utc)
        except OverflowError as erro:
            raise ValueError(mensagem) from erro
        if inicio.year < 1000 or fim <= inicio:
            raise ValueError(mensagem)
        return self


ERROS = {
    1451: (409, "Cadastro possui inscrições vinculadas; preserve o histórico."),
    30007: (409, "Capacidade inferior ao número de confirmações."),
    1062: (409, "Já existe um participante com esse e-mail."),
    30001: (404, "Evento inexistente."),
    30002: (404, "Participante inexistente."),
    30003: (409, "A situação atual do evento não permite esta operação."),
    30004: (409, "Evento sem vagas."),
    30005: (404, "Inscrição inexistente."),
    1205: (503, "Banco ocupado. Tente novamente."),
    1213: (503, "Conflito temporário de transação. Tente novamente."),
    2003: (503, "Banco indisponível. Tente novamente."),
}


@contextmanager
def cursor():
    try:
        conexao = pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "educonnect_api"),
            password=os.environ["DB_PASSWORD"],
            database="educonnect",
            charset="utf8mb4",
            autocommit=True,
            cursorclass=DictCursor,
            connect_timeout=5,
        )
        with conexao, conexao.cursor() as consulta:
            yield consulta
    except pymysql.MySQLError as erro:
        status, mensagem = ERROS.get(erro.args[0], (500, "Erro ao acessar a base de dados."))
        raise HTTPException(status_code=status, detail=mensagem) from erro


def consultar(sql, parametros=()):
    with cursor() as consulta:
        consulta.execute(sql, parametros)
        registros = consulta.fetchall()
    for registro in registros:
        for campo in ("inicio", "fim"):
            if campo in registro:
                registro[campo] = registro[campo].replace(tzinfo=timezone.utc)
    return registros


def executar(sql, parametros):
    with cursor() as consulta:
        consulta.execute(sql, parametros)
        return consulta.lastrowid


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/docs")


@app.get("/saude", tags=["Serviço"], summary="Verificar a conexão com o banco")
def saude():
    consultar("SELECT id FROM ocupacao_evento LIMIT 0")
    return {"status": "ok"}


@app.get("/participantes", tags=["Participantes"], summary="Listar participantes cadastrados")
def listar_participantes():
    return consultar("SELECT id, nome FROM participante ORDER BY nome, id")


@app.post("/participantes", status_code=201, tags=["Participantes"], summary="Cadastrar participante")
def cadastrar_participante(dados: ParticipanteNovo):
    identificador = executar(
        "INSERT INTO participante (nome, email) VALUES (%s, %s)",
        (dados.nome, dados.email),
    )
    return {"id": identificador, **dados.model_dump()}


@app.post("/eventos", status_code=201, tags=["Eventos"], summary="Cadastrar evento")
def cadastrar_evento(dados: EventoNovo):
    inicio = dados.inicio.astimezone(timezone.utc)
    fim = dados.fim.astimezone(timezone.utc)
    identificador = executar(
        "INSERT INTO evento (titulo, inicio, fim, capacidade) VALUES (%s, %s, %s, %s)",
        (dados.titulo, inicio.replace(tzinfo=None), fim.replace(tzinfo=None), dados.capacidade),
    )
    return {"id": identificador, "titulo": dados.titulo, "inicio": inicio, "fim": fim,
            "capacidade": dados.capacidade, "situacao": "PLANEJADO"}


@app.put("/eventos/{evento_id}/abertura", status_code=204, tags=["Eventos"], summary="Abrir evento")
def abrir_evento(evento_id: Id):
    executar("CALL abrir_evento(%s)", (evento_id,))
    return Response(status_code=204)


@app.put("/eventos/{evento_id}/inscricoes/{participante_id}", tags=["Inscrições"], summary="Confirmar inscrição")
def confirmar_inscricao(evento_id: Id, participante_id: Id):
    executar("CALL alterar_inscricao(%s, %s, TRUE)", (evento_id, participante_id))
    return {"evento_id": evento_id, "participante_id": participante_id, "situacao": "CONFIRMADA"}


@app.delete("/eventos/{evento_id}/inscricoes/{participante_id}", status_code=204, tags=["Inscrições"], summary="Cancelar inscrição")
def cancelar_inscricao(evento_id: Id, participante_id: Id):
    executar("CALL alterar_inscricao(%s, %s, FALSE)", (evento_id, participante_id))
    return Response(status_code=204)


@app.get("/eventos/disponiveis", tags=["Eventos"], summary="Listar eventos disponíveis")
def eventos_disponiveis():
    return consultar("""
        SELECT * FROM ocupacao_evento
        WHERE situacao = 'ABERTO' AND vagas_restantes > 0
        ORDER BY inicio, id
    """)


@app.get("/participantes/{participante_id}/inscricoes", tags=["Inscrições"], summary="Listar inscrições do participante")
def inscricoes_do_participante(participante_id: Id):
    if not consultar("SELECT id FROM participante WHERE id = %s", (participante_id,)):
        raise HTTPException(404, "Participante inexistente.")
    return consultar("""
        SELECT i.evento_id, e.titulo, e.inicio, e.fim, i.situacao
        FROM inscricao i JOIN evento e ON e.id = i.evento_id
        WHERE i.participante_id = %s ORDER BY e.inicio, e.id
    """, (participante_id,))


@app.get("/eventos/{evento_id}/participantes", tags=["Inscrições"], summary="Listar participantes confirmados no evento")
def participantes_do_evento(evento_id: Id):
    if not consultar("SELECT id FROM evento WHERE id = %s", (evento_id,)):
        raise HTTPException(404, "Evento inexistente.")
    return consultar("""
        SELECT p.id, p.nome
        FROM inscricao i JOIN participante p ON p.id = i.participante_id
        WHERE i.evento_id = %s AND i.situacao = 'CONFIRMADA' ORDER BY p.nome, p.id
    """, (evento_id,))


@app.get("/relatorios/ocupacao", tags=["Relatórios"], summary="Consultar confirmações e vagas por evento")
def ocupacao():
    return consultar("SELECT * FROM ocupacao_evento ORDER BY id")


@app.get("/relatorios/eventos-sem-inscricoes", tags=["Relatórios"], summary="Listar eventos sem inscrições")
def eventos_sem_inscricoes():
    return consultar("""
        SELECT e.* FROM evento e
        WHERE NOT EXISTS (SELECT 1 FROM inscricao i WHERE i.evento_id = e.id)
        ORDER BY e.id
    """)


@app.get("/relatorios/participantes-em-varios-eventos", tags=["Relatórios"], summary="Listar participantes confirmados em vários eventos")
def participantes_em_varios_eventos():
    return consultar("""
        SELECT p.id, p.nome, COUNT(*) AS eventos_confirmados
        FROM participante p JOIN inscricao i ON i.participante_id = p.id
        WHERE i.situacao = 'CONFIRMADA'
        GROUP BY p.id, p.nome HAVING COUNT(*) > 1 ORDER BY p.id
    """)


@app.get("/relatorios/eventos-lotados", tags=["Relatórios"], summary="Listar eventos lotados")
def eventos_lotados():
    return consultar("SELECT * FROM ocupacao_evento WHERE vagas_restantes = 0 ORDER BY id")



@app.get("/participantes/{participante_id}", tags=["Participantes"])
def obter_participante(participante_id: Id):
    registros = consultar("SELECT id, nome, email FROM participante WHERE id = %s", (participante_id,))
    if not registros:
        raise HTTPException(404, "Participante inexistente.")
    return registros[0]


@app.put("/participantes/{participante_id}", tags=["Participantes"])
def atualizar_participante(participante_id: Id, dados: ParticipanteNovo):
    # Confere existência também quando os valores enviados não mudam.
    with cursor() as consulta:
        consulta.execute("UPDATE participante SET nome = %s, email = %s WHERE id = %s",
                         (dados.nome, dados.email, participante_id))
        if not consulta.rowcount:
            consulta.execute("SELECT id FROM participante WHERE id = %s", (participante_id,))
            if not consulta.fetchone():
                raise HTTPException(404, "Participante inexistente.")
    return {"id": participante_id, **dados.model_dump()}


@app.delete("/participantes/{participante_id}", status_code=204, tags=["Participantes"])
def excluir_participante(participante_id: Id):
    with cursor() as consulta:
        consulta.execute("DELETE FROM participante WHERE id = %s", (participante_id,))
        if not consulta.rowcount:
            raise HTTPException(404, "Participante inexistente.")
    return Response(status_code=204)


@app.get("/eventos", tags=["Eventos"])
def listar_eventos():
    return consultar("SELECT * FROM ocupacao_evento ORDER BY inicio, id")


@app.get("/eventos/{evento_id}", tags=["Eventos"])
def obter_evento(evento_id: Id):
    registros = consultar("SELECT * FROM ocupacao_evento WHERE id = %s", (evento_id,))
    if not registros:
        raise HTTPException(404, "Evento inexistente.")
    return registros[0]


@app.put("/eventos/{evento_id}", tags=["Eventos"])
def atualizar_evento(evento_id: Id, dados: EventoNovo):
    executar("CALL atualizar_evento(%s, %s, %s, %s, %s)", (
        evento_id, dados.titulo,
        dados.inicio.astimezone(timezone.utc).replace(tzinfo=None),
        dados.fim.astimezone(timezone.utc).replace(tzinfo=None), dados.capacidade))
    return obter_evento(evento_id)


@app.delete("/eventos/{evento_id}", status_code=204, tags=["Eventos"])
def excluir_evento(evento_id: Id):
    with cursor() as consulta:
        consulta.execute("DELETE FROM evento WHERE id = %s", (evento_id,))
        if not consulta.rowcount:
            raise HTTPException(404, "Evento inexistente.")
    return Response(status_code=204)
