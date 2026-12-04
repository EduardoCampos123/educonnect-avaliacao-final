USE educonnect;
-- Executar uma vez. As datas do evento sao armazenadas em UTC.
INSERT INTO participante (nome, email) VALUES ('Ana Silva', 'ana@example.test');
SET @ana = LAST_INSERT_ID();
INSERT INTO participante (nome, email) VALUES ('Bruno Lima', 'bruno@example.test');
SET @bruno = LAST_INSERT_ID();

INSERT INTO evento (titulo, inicio, fim, capacidade)
VALUES ('Workshop de SQL', '2027-02-05 22:00:00', '2027-02-05 23:30:00', 1);
SET @sql = LAST_INSERT_ID();
INSERT INTO evento (titulo, inicio, fim, capacidade)
VALUES ('Palestra de Python', '2027-02-06 22:00:00', '2027-02-06 23:30:00', 3);
SET @python = LAST_INSERT_ID();
INSERT INTO evento (titulo, inicio, fim, capacidade)
VALUES ('Curso de APIs', '2027-02-07 22:00:00', '2027-02-07 23:30:00', 10);

CALL abrir_evento(@sql);
CALL abrir_evento(@python);
CALL alterar_inscricao(@sql, @bruno, TRUE);
CALL alterar_inscricao(@sql, @bruno, FALSE);
CALL alterar_inscricao(@sql, @ana, TRUE);
CALL alterar_inscricao(@python, @ana, TRUE);
SELECT id, titulo, confirmados, vagas_restantes FROM ocupacao_evento ORDER BY id;

