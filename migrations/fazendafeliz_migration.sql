CREATE TABLE IF NOT EXISTS fazenda_feliz(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT,
    value DOUBLE PRECISION NOT NULL UNIQUE,
    data_now DATE NOT NULL,
    fazenda_triste_value_fk DOUBLE PRECISION REFERENCES fazenda_triste(value),
    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0),
    CONSTRAINT value_unique UNIQUE (value)
);
