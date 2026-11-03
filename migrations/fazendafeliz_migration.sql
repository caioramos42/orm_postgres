CREATE TABLE IF NOT EXISTS fazendafeliz(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT,
    value DOUBLE PRECISION NOT NULL UNIQUE,
    data_now DATE NOT NULL,
    fazenda_triste_id INTEGER REFERENCES fazendatriste(id),
    PRIMARY KEY (id),
    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0)
);
