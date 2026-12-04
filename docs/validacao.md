# Verificação da entrega

Verificação em 04/12/2026:

- Dependências de requirements.txt instaladas com sucesso em ambiente virtual Python 3.14.
- Importação da aplicação e análise de sintaxe de main.py e verificar.py concluídas.
- Validações de nome/e-mail, capacidade zero e data que excede UTC representável rejeitaram as entradas.
- Collection JSON válida, com 22 requisições distintas cobrindo as 22 rotas da aplicação (incluindo redirecionamento da raiz).
- docker compose config --quiet aprovado.

Não foi possível executar Docker/MySQL: o usuário do ambiente não tem acesso ao socket Docker. A tentativa de liberar o socket causou falha do isolamento do terminal. Portanto o build das imagens, a execução das rotinas SQL e os testes de integração ainda precisam ser executados.

O workflow .github/workflows/integracao.yml executa docker compose up -d --build --wait e python3 verificar.py em ubuntu-latest após publicação. Ele verifica também CRUD, integridade do histórico e capacidade durante atualização. O workflow ainda não foi executado.

O repositório Git foi inicializado localmente. A publicação não foi concluída: a CLI encontrou erro de conexão e o acesso ao GitHub pelo navegador não foi autorizado. O README contém o comando de publicação. O ZIP não inclui a pasta .git.
