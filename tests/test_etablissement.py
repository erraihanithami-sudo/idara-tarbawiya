from idara.services import etablissement as et




def test_pionniere_par_unite(conn, dossier):
    """قرار المدير 2026-11-28: الريادة لكل وحدة مدرسية في المجموعة المدرسية."""
    e = et.Etablissement(nom_ar="مجموعة مدرسية تجريبية", direction_ar="م", academie_ar="أ",
                         type_etab="groupe", est_pionniere="1")
    et.appliquer_configuration_initiale(conn, dossier, et.ConfigurationInitiale(
        etablissement=e, directeur=et.Directeur(nom_ar="المدير", prenom_ar="أحمد", sexe="M", ppr="1000000"),
        annee="2026/2027", unites=["الوحدة المركزية", "فرعية أ", "فرعية ب"], unites_pionnieres=["الوحدة المركزية"]))
    st = et.statut_pionnier(conn)
    assert st["etat"] == "partielle" and st["unites"] == ["الوحدة المركزية"]
    assert st["autres"] == ["فرعية أ", "فرعية ب"] and "رائدة جزئياً" in st["texte"]
    assert et.unite_est_pionniere(conn, "الوحدة المركزية") and not et.unite_est_pionniere(conn, "فرعية أ")
    assert et.unite_est_pionniere(conn, None)
    et.definir_unites_pionnieres(conn, ["الوحدة المركزية", "فرعية أ", "فرعية ب"])
    assert et.statut_pionnier(conn)["etat"] == "toute"
    et.definir_unites_pionnieres(conn, [])
    assert et.statut_pionnier(conn)["etat"] == "aucune" and not et.lire_etablissement(conn).est_pionniere
    # علامة قديمة دون تحديد الوحدات: المؤسسة كلها
    conn.execute("UPDATE etablissement SET est_pionniere='1'")
    assert et.statut_pionnier(conn)["etat"] == "toute"
