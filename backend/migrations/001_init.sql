-- Catalogue : une ligne par musique ou vidéo connue du moteur.
CREATE TABLE media (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind        TEXT        NOT NULL CHECK (kind IN ('music', 'video')),
    title       TEXT        NOT NULL CHECK (length(title) BETWEEN 1 AND 300),
    author      TEXT        NOT NULL DEFAULT '',
    source_url  TEXT,
    duration_s  REAL        NOT NULL CHECK (duration_s > 0),
    sha256      CHAR(64)    NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Empreintes audio : ~40 lignes par seconde de son.
-- Pas de clé primaire : la même paire (hash, t) peut apparaître plusieurs fois
-- et une clé artificielle doublerait la taille de la table pour rien.
CREATE TABLE audio_fingerprint (
    hash      INTEGER NOT NULL,
    media_id  INTEGER NOT NULL REFERENCES media (id) ON DELETE CASCADE,
    t         INTEGER NOT NULL
);

-- Index couvrant : la recherche lit uniquement l'index, jamais la table.
CREATE INDEX audio_fingerprint_hash_idx ON audio_fingerprint (hash) INCLUDE (media_id, t);
CREATE INDEX audio_fingerprint_media_idx ON audio_fingerprint (media_id);

-- Empreintes vidéo : vecteurs chargés dans FAISS au démarrage du worker.
CREATE TABLE video_fingerprint (
    media_id  INTEGER  NOT NULL REFERENCES media (id) ON DELETE CASCADE,
    t         INTEGER  NOT NULL,
    variant   SMALLINT NOT NULL,
    vector    BYTEA    NOT NULL,
    PRIMARY KEY (media_id, t, variant)
);
