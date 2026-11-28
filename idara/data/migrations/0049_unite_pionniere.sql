-- الريادة لكل وحدة مدرسية (المدير 2026-11-28): في المجموعة المدرسية قد تكون الوحدة المركزية وحدها رائدة، أو بعض
-- الوحدات. مؤسسة كانت معلّمة «رائدة» تُعلَّم كل وحداتها رائدة فلا يتغير ما يراه المستعمل.
ALTER TABLE unite_scolaire ADD COLUMN est_pionniere INTEGER NOT NULL DEFAULT 0;
UPDATE unite_scolaire SET est_pionniere = 1
 WHERE (SELECT est_pionniere FROM etablissement WHERE id = 1) = '1';
