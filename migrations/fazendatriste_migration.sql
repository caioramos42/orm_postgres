CREATE TABLE IF NOT EXISTS fazendatriste(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT,
    value DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0),
    CONSTRAINT value_unique UNIQUE (value)
);
