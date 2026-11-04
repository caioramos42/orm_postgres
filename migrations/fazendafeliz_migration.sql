CREATE TABLE IF NOT EXISTS fazenda_feliz(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT,
    value SMALLINT NOT NULL UNIQUE,
    data_now DATE NOT NULL,
    fazenda_triste_value_fk SMALLINT REFERENCES fazenda_triste(value),
    CONSTRAINT id_bigger_then_zero CHECK (id > 0 AND id <> 0),
    CONSTRAINT value_unique_fazenda_feliz UNIQUE (value)
);
