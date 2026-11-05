CREATE TABLE IF NOT EXISTS fazenda_triste(
    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    value SMALLINT GENERATED ALWAYS AS IDENTITY,
    alqueres BIGINT NOT NULL,
    money NUMERIC(1,2) NOT NULL,
    name TEXT DEFAULT 'flamengooo',
    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0),
    CONSTRAINT value_unique UNIQUE (value)
);
