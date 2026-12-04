USE educonnect;

-- A conta inicializada pelo Compose e configurada para operar somente por estas permissoes.
REVOKE ALL PRIVILEGES ON educonnect.* FROM 'educonnect_api'@'%';
GRANT SELECT ON educonnect.* TO 'educonnect_api'@'%';
GRANT INSERT (nome, email) ON educonnect.participante TO 'educonnect_api'@'%';
GRANT INSERT (titulo, inicio, fim, capacidade) ON educonnect.evento TO 'educonnect_api'@'%';
GRANT EXECUTE ON PROCEDURE educonnect.abrir_evento TO 'educonnect_api'@'%';
GRANT EXECUTE ON PROCEDURE educonnect.alterar_inscricao TO 'educonnect_api'@'%';


GRANT UPDATE (nome, email), DELETE ON educonnect.participante TO 'educonnect_api'@'%';
GRANT DELETE ON educonnect.evento TO 'educonnect_api'@'%';
GRANT EXECUTE ON PROCEDURE educonnect.atualizar_evento TO 'educonnect_api'@'%';
