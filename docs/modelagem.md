# Modelagem e justificativa técnica

## Modelo entidade-relacionamento

```mermaid
erDiagram
    PARTICIPANTE ||--o{ INSCRICAO : realiza
    EVENTO ||--o{ INSCRICAO : recebe
    PARTICIPANTE {
        int id PK
        string nome
        string email UK
    }
    EVENTO {
        int id PK
        string titulo
        datetime inicio
        datetime fim
        int capacidade
        string situacao
    }
    INSCRICAO {
        int evento_id PK, FK
        int participante_id PK, FK
        string situacao
    }
```

Um participante cadastrado pode ter de zero a muitas inscrições. Um evento também pode receber de zero a muitas inscrições ao longo de sua existência, com o limite de capacidade aplicado às confirmadas. Cada inscrição pertence a exatamente um participante e um evento. A associação resolve a relação N:M e é a origem da situação da inscrição.

## Modelo relacional e estrutura física

| Relação | Atributos | Regra representada |
|---|---|---|
| PARTICIPANTE | **id** PK, nome, email UQ | Identifica a pessoa por um código estável. O nome identifica a pessoa na listagem. O e-mail é o identificador de cadastro adotado pelo projeto, com unicidade sem distinção de caixa. |
| EVENTO | **id** PK, titulo, inicio, fim, capacidade, situacao | O título descreve a oferta e pode se repetir em edições distintas. Início e fim representam o período. Capacidade é o limite de confirmações. A situação controla se o evento aceita inscrições. |
| INSCRICAO | **evento_id** PK/FK → EVENTO.id, **participante_id** PK/FK → PARTICIPANTE.id, situacao | A chave composta identifica o vínculo e impede duplicidade. As FKs exigem cadastros existentes e restringem a remoção de pais referenciados. A situação determina se o vínculo ocupa vaga. |

- Identificadores usam `INT UNSIGNED` e os cadastros usam `AUTO_INCREMENT`. As FKs usam o mesmo tipo dos campos referenciados.
- Textos obrigatórios usam `VARCHAR` e `NOT NULL`. O esquema reserva 120 caracteres para nome, 160 para título e 254 para e-mail. Os `CHECK` rejeitam nomes e títulos em branco e formatos elementares de e-mail. A API usa validação mais completa de e-mail.
- `DATETIME(6)` guarda o instante em UTC com precisão de microssegundos. A API exige fuso na entrada e converte para UTC. O `CHECK (fim > inicio)` rejeita períodos invertidos ou vazios.
- `CHECK` garante capacidade positiva e os domínios de situação. A collation binária dos campos de situação exige a grafia exata. O valor padrão de evento é `PLANEJADO`.
- A PK composta começa por evento para acesso ao par. O índice em `(evento_id, situacao)` atende contagem e listagem de confirmados. O índice em `(participante_id, situacao)` apoia o histórico do participante e a FK correspondente. O índice em `(situacao, inicio)` apoia a seleção de eventos abertos.
- A view `ocupacao_evento` calcula confirmações e vagas a partir das inscrições. O `LEFT JOIN` preserva eventos sem confirmações. A capacidade e o resultado da contagem vêm da mesma consulta, eliminando a necessidade de sincronizar um contador armazenado.
- Nome e e-mail dependem do participante. Título, período, capacidade e situação do evento dependem do evento. A situação da inscrição depende do par completo. Essa separação mantém cada fato em um lugar e evita atualizar cópias de títulos e nomes quando os cadastros mudarem.
- Os relatórios reúnem os dados com `JOIN`, `NOT EXISTS` e `GROUP BY ... HAVING`, conforme a pergunta. A contagem sob bloqueio usa o índice do evento e das confirmações. Seu custo cresce com a quantidade de confirmações do próprio evento.

## Regras operacionais

| Operação | Decisão |
|---|---|
| Cadastrar evento | O novo evento fica planejado. A conta da aplicação insere somente título, período e capacidade, aplicando o valor padrão. |
| Abrir evento | A rotina permite a transição de planejado para aberto. Repetir a abertura de um evento aberto é sucesso. Os estados encerrado e cancelado pertencem ao domínio, mas a avaliação solicita somente a ação de abrir. |
| Confirmar inscrição | Exige evento aberto, participante cadastrado e vaga disponível. Repetir a solicitação para um vínculo já confirmado devolve sucesso, inclusive se o evento estiver lotado ou tiver mudado de situação. |
| Cancelar inscrição | Muda o vínculo para cancelado, liberando a vaga. Pode ser realizado em qualquer situação do evento. Repetir o cancelamento devolve sucesso quando o vínculo existe. |
| Reinscrever após cancelamento | Reativa o mesmo vínculo se o evento estiver aberto e houver vaga. O registro representa o estado atual e conserva o cancelamento até a reinscrição. O case não exige histórico de tentativas ou de transições. |
| Consultas | Evento disponível significa aberto e com vaga. As datas são o período de realização. Um evento sem inscrições nunca teve vínculo registrado, inclusive cancelado. A lista de participantes e a consulta de pessoas em vários eventos consideram só confirmações. |

## Concorrência e atomicidade

A confirmação e o cancelamento são executados por uma rotina MySQL que abre uma transação InnoDB em `READ COMMITTED`. A rotina primeiro adquire um bloqueio exclusivo na linha do evento usando `SELECT ... FOR UPDATE` pela PK. Uma segunda operação sobre o mesmo evento aguarda a primeira liberar esse bloqueio. A abertura segue a mesma ordem de bloqueio.

Ao disputar a última vaga, a primeira transação conta as confirmações, grava a inscrição e confirma com `COMMIT`. A segunda obtém o bloqueio em seguida. Sua leitura enxerga a confirmação já persistida e a rotina retorna erro de lotação. Se a primeira operação falhar, o manipulador executa `ROLLBACK` e propaga o erro. Um cancelamento concorrente segue a mesma ordem e somente disponibiliza a vaga depois do commit. Eventos diferentes usam linhas de bloqueio diferentes.

A capacidade exige uma regra que cruza linhas e tabelas. O MySQL aplica a regra pela rotina e pelas permissões da conta da API. Essa conta tem leitura, inserção nos campos necessários dos cadastros e execução das rotinas. Alterar diretamente inscrições, capacidade ou situação exige privilégio administrativo. A atualização de capacidade da API passa pela rotina atualizar_evento, que usa o mesmo bloqueio da inscrição e impede reduzir o limite abaixo das confirmações. A conta da API também pode atualizar nome/e-mail e excluir cadastros sem vínculos; as FKs impedem exclusão de cadastros com histórico. A carga de demonstração usa as mesmas rotinas. Administradores devem manter esse caminho para preservar a regra. As rotinas controlam o próprio commit e devem ser chamadas fora de uma transação do chamador.

O conector usa SQL parametrizado e uma conexão por operação para isolar sessões. A API transforma violações de negócio em 404 ou 409, problemas temporários de bloqueio em 503 e entradas inválidas em 422. Em caso de perda da resposta após o commit, o cliente pode repetir confirmação ou cancelamento para obter o mesmo estado, desde que uma operação contrária não tenha ocorrido nesse intervalo.

Referências do MySQL 8.4. [Bloqueios do InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html), [níveis de isolamento](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html) e [permissões de coluna e rotina](https://dev.mysql.com/doc/refman/8.4/en/grant.html).

