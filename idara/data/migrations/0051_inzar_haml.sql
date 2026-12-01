-- طلب المدير (2026-12-01، فكرة مأخوذة من Le Gestionnaire 1.9.8 ومبرمجة بطريقتنا):
-- 1) الإنذار المبكر للهدر: أيام غياب التلميذ في الشهر (اختيارية، تُدخل من نافذة منبثقة) تضاف إلى مؤشرات
--    موجودة (التأخر الدراسي حسب السن، التكرار، ملاحظات السلوك، التعثر في الرائز).
CREATE TABLE absence_eleve (
    eleve_id  INTEGER NOT NULL REFERENCES eleve(id) ON DELETE CASCADE,
    annee_id  INTEGER NOT NULL REFERENCES annee_scolaire(id),
    mois      TEXT    NOT NULL CHECK (mois GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    jours     REAL    NOT NULL CHECK (jours > 0 AND jours <= 31),
    PRIMARY KEY (eleve_id, annee_id, mois)
);
-- 2) تتبع حمل الأستاذات: تاريخ الولادة المرتقب فقط، لتهيئة رخصة الولادة والتعويض مسبقاً.
--    معطى صحي حساس: يظهر في بطاقة الموظفة و«ماذا أفعل اليوم؟» ولا يُطبع في أي وثيقة.
CREATE TABLE suivi_grossesse (
    id            INTEGER PRIMARY KEY,
    personnel_id  INTEGER NOT NULL REFERENCES personnel(id) ON DELETE CASCADE,
    date_prevue   TEXT    NOT NULL,
    remarques     TEXT,
    cloture       INTEGER NOT NULL DEFAULT 0 CHECK (cloture IN (0,1)),
    cree_le       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE UNIQUE INDEX ux_grossesse_ouverte ON suivi_grossesse(personnel_id) WHERE cloture = 0;
