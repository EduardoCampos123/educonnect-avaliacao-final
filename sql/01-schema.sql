CREATE DATABASE IF NOT EXISTS educonnect CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE educonnect;

CREATE TABLE participante (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    email VARCHAR(254) COLLATE utf8mb4_0900_as_ci NOT NULL,
    CONSTRAINT uq_participante_email UNIQUE (email),
    CONSTRAINT ck_participante_nome CHECK (nome REGEXP '[^[:space:]]'),
    CONSTRAINT ck_participante_email CHECK (
        email NOT REGEXP '[[:space:]]' AND email REGEXP '^[^@]+@[^@]+[.][^@]+$'
    )
) ENGINE=InnoDB;

CREATE TABLE evento (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(160) NOT NULL,
    inicio DATETIME(6) NOT NULL,
    fim DATETIME(6) NOT NULL,
    capacidade INT UNSIGNED NOT NULL,
    situacao VARCHAR(10) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'PLANEJADO',
    CONSTRAINT ck_evento_titulo CHECK (titulo REGEXP '[^[:space:]]'),
    CONSTRAINT ck_evento_periodo CHECK (fim > inicio),
    CONSTRAINT ck_evento_capacidade CHECK (capacidade > 0),
    CONSTRAINT ck_evento_situacao CHECK (situacao IN ('PLANEJADO','ABERTO','ENCERRADO','CANCELADO')),
    INDEX ix_evento_situacao_inicio (situacao, inicio)
) ENGINE=InnoDB;

CREATE TABLE inscricao (
    evento_id INT UNSIGNED NOT NULL,
    participante_id INT UNSIGNED NOT NULL,
    situacao VARCHAR(10) COLLATE utf8mb4_0900_bin NOT NULL,
    PRIMARY KEY (evento_id, participante_id),
    CONSTRAINT fk_inscricao_evento FOREIGN KEY (evento_id) REFERENCES evento (id),
    CONSTRAINT fk_inscricao_participante FOREIGN KEY (participante_id) REFERENCES participante (id),
    CONSTRAINT ck_inscricao_situacao CHECK (situacao IN ('CONFIRMADA','CANCELADA')),
    INDEX ix_inscricao_evento_situacao (evento_id, situacao),
    INDEX ix_inscricao_participante_situacao (participante_id, situacao)
) ENGINE=InnoDB;

CREATE VIEW ocupacao_evento AS
SELECT e.id, e.titulo, e.inicio, e.fim, e.situacao, e.capacidade,
       COUNT(i.participante_id) AS confirmados,
       e.capacidade - COUNT(i.participante_id) AS vagas_restantes
FROM evento AS e
LEFT JOIN inscricao AS i ON i.evento_id = e.id AND i.situacao = 'CONFIRMADA'
GROUP BY e.id, e.titulo, e.inicio, e.fim, e.situacao, e.capacidade;

DELIMITER $$
CREATE PROCEDURE abrir_evento(IN p_evento INT UNSIGNED)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_situacao VARCHAR(10);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    START TRANSACTION;
    SELECT situacao INTO v_situacao FROM evento WHERE id = p_evento FOR UPDATE;
    IF v_situacao IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30001, MESSAGE_TEXT = 'Evento inexistente';
    END IF;
    IF v_situacao NOT IN ('PLANEJADO', 'ABERTO') THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30003, MESSAGE_TEXT = 'Evento nao pode ser aberto';
    END IF;
    IF v_situacao = 'PLANEJADO' THEN
        UPDATE evento SET situacao = 'ABERTO' WHERE id = p_evento;
    END IF;
    COMMIT;
END$$

CREATE PROCEDURE alterar_inscricao(
    IN p_evento INT UNSIGNED, IN p_participante INT UNSIGNED, IN p_confirmar BOOLEAN
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_evento VARCHAR(10);
    DECLARE v_capacidade INT UNSIGNED;
    DECLARE v_inscricao VARCHAR(10);
    DECLARE v_confirmados BIGINT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF p_confirmar IS NULL OR p_confirmar NOT IN (0, 1) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30006, MESSAGE_TEXT = 'Acao de inscricao invalida';
    END IF;

    SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
    START TRANSACTION;
    SELECT situacao, capacidade INTO v_evento, v_capacidade
    FROM evento WHERE id = p_evento FOR UPDATE;

    IF v_evento IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30001, MESSAGE_TEXT = 'Evento inexistente';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM participante WHERE id = p_participante) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30002, MESSAGE_TEXT = 'Participante inexistente';
    END IF;
    SELECT situacao INTO v_inscricao FROM inscricao
    WHERE evento_id = p_evento AND participante_id = p_participante;

    IF p_confirmar = 1 AND (v_inscricao IS NULL OR v_inscricao = 'CANCELADA') THEN
        IF v_evento <> 'ABERTO' THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30003, MESSAGE_TEXT = 'Evento fora da situacao ABERTO';
        END IF;
        SELECT COUNT(*) INTO v_confirmados FROM inscricao
        WHERE evento_id = p_evento AND situacao = 'CONFIRMADA';
        IF v_confirmados >= v_capacidade THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30004, MESSAGE_TEXT = 'Evento sem vagas';
        END IF;
        INSERT INTO inscricao (evento_id, participante_id, situacao)
        VALUES (p_evento, p_participante, 'CONFIRMADA')
        ON DUPLICATE KEY UPDATE situacao = 'CONFIRMADA';
    ELSEIF p_confirmar = 0 THEN
        IF v_inscricao IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30005, MESSAGE_TEXT = 'Inscricao inexistente';
        END IF;
        IF v_inscricao = 'CONFIRMADA' THEN
            UPDATE inscricao SET situacao = 'CANCELADA'
            WHERE evento_id = p_evento AND participante_id = p_participante;
        END IF;
    END IF;
    COMMIT;
END$$
DELIMITER ;


DELIMITER $$
CREATE PROCEDURE atualizar_evento(
    IN p_id INT UNSIGNED, IN p_titulo VARCHAR(160),
    IN p_inicio DATETIME(6), IN p_fim DATETIME(6), IN p_capacidade INT UNSIGNED
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_id INT UNSIGNED;
    DECLARE v_confirmados BIGINT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
    START TRANSACTION;
    SELECT id INTO v_id FROM evento WHERE id = p_id FOR UPDATE;
    IF v_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30001, MESSAGE_TEXT = 'Evento inexistente';
    END IF;
    SELECT COUNT(*) INTO v_confirmados FROM inscricao
    WHERE evento_id = p_id AND situacao = 'CONFIRMADA';
    IF p_capacidade < v_confirmados THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 30007, MESSAGE_TEXT = 'Capacidade inferior as confirmacoes';
    END IF;
    UPDATE evento SET titulo = p_titulo, inicio = p_inicio, fim = p_fim,
        capacidade = p_capacidade WHERE id = p_id;
    COMMIT;
END$$
DELIMITER ;
