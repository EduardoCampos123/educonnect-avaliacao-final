# EduConnect

**Grupo As divas**  
Eduardo Campos, João Vitor e Evelyn

Projeto de Banco de Dados 1. A API FastAPI usa MySQL e tem três tabelas: `participante`, `evento` e `inscricao`.

## Como executar

1. Clone o repositório (ou extraia o ZIP) e abra um terminal na pasta que contém `docker-compose.yml`.
2. Abra o Docker Desktop. No Linux, use Docker Engine com o plugin Docker Compose. A primeira execução baixa as imagens e as dependências.
3. Execute `docker compose up`.
4. Abra [http://localhost:8000/docs](http://localhost:8000/docs). O Swagger do FastAPI carrega os arquivos da interface pela internet. Em cada rota, use **Try it out**, preencha os dados e clique em **Execute**.

O MySQL inicializa o esquema automaticamente. O Compose inclui credenciais para execução local. Para conferir se a API acessa a base, abra [http://localhost:8000/saude](http://localhost:8000/saude) e procure `{"status":"ok"}`.

## Teste rápido

1. Em `POST /participantes`, cadastre duas pessoas com e-mails diferentes. Guarde os `id` retornados.
2. Em `POST /eventos`, cadastre um evento usando o exemplo de JSON e `capacidade` igual a `1`. Guarde o `id` do evento.
3. Use `PUT /eventos/{evento_id}/abertura`. A confirmação de abertura retorna HTTP `204`.
4. No `PUT /eventos/{evento_id}/inscricoes/{participante_id}`, confirme a primeira pessoa. Tente confirmar a segunda. A segunda tentativa retorna `409` com `Evento sem vagas.`
5. Use o `DELETE` da inscrição da primeira pessoa, confirme a segunda e consulte `GET /relatorios/ocupacao`. O evento deve ter `1` confirmado e `0` vagas restantes.

Para testar duas requisições concorrentes, deixe a API rodando e execute `python verificar.py` com Python 3 instalado. O roteiro cria dados próprios e pode ser repetido. Se você usa uma porta diferente, configure `EDUCONNECT_BASE_URL` antes de executar o roteiro.

## Arquivos do projeto

- `app/main.py` tem os cadastros, as rotas e as consultas SQL parametrizadas.
- `sql/01-schema.sql` cria tabelas, índices, a view de ocupação e as rotinas de escrita.
- `sql/02-permissoes.sql` restringe o acesso da conta da API.
- `sql/demo.sql` tem uma demonstração opcional. Para carregá-la uma vez, execute `docker compose exec db mysql -uroot -p`, informe a senha local `educonnect-root-dev` e digite `SOURCE /demo.sql;` no prompt do MySQL. Se você definiu outra senha, use a sua.
- [docs/modelagem.md](docs/modelagem.md) contém o modelo entidade-relacionamento, o modelo relacional e a justificativa técnica.

## Encerrar ou resolver problemas

- `docker compose down` para os serviços e preserva os dados no volume.
- `docker compose logs db api` mostra mensagens de inicialização.
- Se a porta 8000 estiver ocupada, crie um arquivo `.env` ao lado do Compose com `EDUCONNECT_PORT=8001`, execute o comando de início novamente e acesse `http://localhost:8001/docs`.
- `docker compose down -v` exclui os dados do volume. Use apenas se quiser recriar o banco do zero.

## Collection do Insomnia

Importe `insomnia/EduConnect.json` pelo menu de importação do Insomnia. A collection contém todas as rotas, agrupadas por Serviço, Participantes, Eventos, Inscrições e Relatórios. O ambiente já aponta para `http://localhost:8000`. Os cadastros salvam automaticamente `participante_id` e `evento_id` para as demais requisições por scripts After-response. Referência: [scripts do Insomnia](https://developer.konghq.com/insomnia/scripts/).

Siga o teste rápido acima. Para a segunda pessoa, guarde o primeiro ID e alterne `participante_id` no ambiente para testar lotação, cancelamento e reinscrição. Use e-mails novos em cada execução. Os corpos de PUT de cadastros são completos; editar um evento preserva sua situação e rejeita capacidade menor que o total de confirmações. Para testar exclusão, crie cadastros sem inscrições: cadastros com qualquer inscrição vinculada retornam 409, mesmo após cancelamento, preservando o histórico.

Consulte [a lista de rotas](docs/rotas.md). Há consulta individual e CRUD de participantes e eventos. As situações ENCERRADO e CANCELADO estão reservadas no modelo; o fluxo implementado é planejar, abrir, inscrever, cancelar inscrição e reinscrever.

## Verificação automatizada

Com os serviços iniciados, execute `python3 verificar.py` (no Windows, `python verificar.py`). O roteiro verifica validações, relatórios, disputa concorrente da última vaga e CRUD. Não exige instalar dependências no host. A API e as suas dependências são instaladas na imagem Docker.

O esquema e as permissões são aplicados no primeiro início de um volume vazio. Uma instalação antiga precisa de migração ou de recriação explícita do volume; o comando `docker compose down -v` apaga todos os dados. Uma cópia recém-clonada inicia sem registros e fica pronta para os cadastros da collection.

## Publicar a entrega

Na pasta do projeto, com Git e GitHub CLI autenticados:

```bash
git init -b main
git add .
git commit -m "Entrega final EduConnect"
gh repo create educonnect-avaliacao-final --public --source=. --remote=origin --push
```

Entregue a URL pública gerada. As credenciais padrão do Compose são somente para avaliação local.

Veja [o registro de validação](docs/validacao.md) para os testes executados e as limitações do ambiente de preparação.
