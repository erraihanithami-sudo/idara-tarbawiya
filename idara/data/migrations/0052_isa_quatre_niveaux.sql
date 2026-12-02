-- طلب المدير (2026-12-02): أربع فئات لتحديد مستوى التحكم بدل ثلاث.
--   A متحكم (معدل 8–10، الوزن 3)، B تحكم نسبي (6–8، الوزن 2)، C تحكم أدنى (4–6، الوزن 1)،
--   D غير متحكم (أقل من 4، الوزن 0، تدخل عاجل).
--   ISA2 = α × (3A + 2B + 1C) / 3، والنسب من مجموع التلاميذ بما فيهم فئة D.
ALTER TABLE isa_resultat ADD COLUMN nb_d INTEGER NOT NULL DEFAULT 0 CHECK (nb_d >= 0);
CREATE TABLE isa_eleve_n (
  annee_id    INTEGER NOT NULL REFERENCES annee_scolaire(id),
  code_massar TEXT NOT NULL,
  eleve_id    INTEGER REFERENCES eleve(id),
  classe      TEXT,
  phase       INTEGER NOT NULL CHECK (phase BETWEEN -1 AND 8),
  matiere     TEXT NOT NULL CHECK (matiere IN ('ar','fr','ma')),
  niveau      TEXT NOT NULL CHECK (niveau IN ('A','B','C','D')),
  source      TEXT,
  PRIMARY KEY (annee_id, code_massar, phase, matiere)
);
INSERT INTO isa_eleve_n SELECT annee_id, code_massar, eleve_id, classe, phase, matiere, niveau, source FROM isa_eleve;
DROP TABLE isa_eleve;
ALTER TABLE isa_eleve_n RENAME TO isa_eleve;
CREATE INDEX idx_isa_eleve_eleve ON isa_eleve(eleve_id);
