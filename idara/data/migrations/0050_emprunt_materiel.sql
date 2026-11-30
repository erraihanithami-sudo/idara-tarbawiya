-- سجل إعارة الوسائل التعليمية والتجهيزات (طلب المدير 2026-11-30): الوسيلة، الأستاذ(ة)، تاريخ الاستعارة والحالة
-- عندها، ثم تاريخ الإرجاع والحالة عنده. السطر الذي لا تاريخ إرجاع له وسيلةٌ معارة حالياً.
CREATE TABLE emprunt_materiel (
    id             INTEGER PRIMARY KEY,
    materiel       TEXT    NOT NULL,
    inventaire_id  INTEGER REFERENCES inventaire(id) ON DELETE SET NULL,
    quantite       INTEGER NOT NULL DEFAULT 1 CHECK (quantite > 0),
    personnel_id   INTEGER REFERENCES personnel(id) ON DELETE SET NULL,
    emprunteur     TEXT    NOT NULL,
    date_emprunt   TEXT    NOT NULL,
    etat_emprunt   TEXT    NOT NULL,
    date_retour    TEXT,
    etat_retour    TEXT,
    remarques      TEXT,
    cree_le        TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_emprunt_en_cours ON emprunt_materiel(date_retour);
