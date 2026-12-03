"""النافذة الرئيسية: القائمة الجانبية والصفحات."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QInputDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QScrollArea,
                               QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from idara import NOM_APPLICATION, __version__, marque
from idara.data.db import ouvrir_base
from idara.data.dossier import DossierDonnees
from idara.services import annee as annee_srv
from idara.services import calendrier as cal_srv
from idara.services import config as config_srv
from idara.services import eleves as el
from idara.services import etablissement as etab_srv
from idara.services import import_eleves as imp
from idara.services import personnel as rh
from idara.services import sauvegarde
from idara.services import tableau_bord as tb_srv
from idara.services.etablissement import ErreurValidation
from idara.services.textes import date_longue_ar
from idara.ui import icones, theme
from idara.ui.composants import carte, entete, page_defilante
from idara.ui.formulaires import FormDirecteur, FormEtablissement, FormIdentite
from idara.ui.saisie import message
from idara.ui.page_documents import PageDocuments
from idara.ui.page_import import PageImport
from idara.ui.page_eleves import PageEleves
from idara.ui.page_anciens import PageAnciens
from idara.ui.page_personnel import PagePersonnel
from idara.ui.page_fa import PageFa
from idara.ui.page_mouvements import PageMouvements
from idara.ui.page_comportement import PageComportement
from idara.ui.page_conseils import PageConseils
from idara.ui.page_associations import PageAssociations
from idara.ui.page_tarqiya import PageTarqiya
from idara.ui.page_conseils_etab import PageConseilsEtab
from idara.ui.page_pedagogie import PagePerformance, PageRiyada, PageTarl, PageVieScolaire
from idara.ui.page_tanzim import PageTanzim
from idara.ui.page_calendrier import PageCalendrier
from idara.ui.page_guide import PageGuide
from idara.ui.page_statistiques import PageStatistiques
from idara.ui.page_inscriptions import PageInscriptions
from idara.ui.page_absences import PageAbsences
from idara.ui.page_soutien import PageSoutien
from idara.ui.page_emprunts import PageEmprunts
from idara.ui.page_inzar import PageInzar
from idara.ui.page_inventaire import PageInventaire
from idara.ui.page_structure import PageStructure
from idara.ui.page_parents import PageParents
from idara.ui.page_passation import PagePassation
from idara.ui.page_sabboura import PageSabboura
from idara.ui.page_vie_admin import PageAssoLegal, PageEmplois, PageGarde, PageTransport
from idara.ui.page_projet import PageProjet
from idara.ui.page_communication import PageCommunication
from idara.ui.page_registre import PageRegistres
from idara.ui.rihab import BandeauPage, PageRahba
from idara.ui.page_pv_rh import PagePvRh
from idara.ui.page_examen import PageExamen
from idara.ui.page_conges import PageConges, PageSortants
from idara.ui.zellige import BandeZellige, FondZellige, LogoMarque


class Jauge(QWidget):
    """مؤشر دائري: النسبة في الوسط، والعنوان والملاحظة تحته (رسم بالكود)."""

    def __init__(self, titre: str, taux: float | None, note: str = "", couleur: str = theme.SARCELLE):
        super().__init__()
        self.titre, self.taux, self.note, self.couleur = titre, taux, note, couleur
        self.setMinimumSize(150, 215)
        from PySide6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(180, 215)

    def paintEvent(self, _ev) -> None:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QFont, QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        d = min(self.width() - 20, 130)
        r = QRectF((self.width() - d) / 2, 8, d, d)
        p.setPen(QPen(QColor(theme.LIGNE), 14, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(r, 0, 360 * 16)
        if self.taux is not None:
            p.setPen(QPen(QColor(self.couleur), 14, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, -int(min(self.taux, 100) / 100 * 360 * 16))
        p.setPen(QColor(theme.MARINE))
        f = QFont(self.font())
        f.setPointSize(16)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, "—" if self.taux is None else f"\u2066{self.taux:g}%\u2069")
        f.setPointSize(10)
        p.setFont(f)
        y = int(r.bottom()) + 8
        p.drawText(QRectF(0, y, self.width(), 22), Qt.AlignHCenter | Qt.AlignTop, self.titre)
        f.setBold(False)
        f.setPointSize(9)
        p.setFont(f)
        p.setPen(QColor(theme.GRIS))
        p.drawText(QRectF(4, y + 22, self.width() - 8, 44), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self.note)
        p.end()


class PageTableauBord(QWidget):
    def __init__(self, fenetre: "FenetrePrincipale"):
        super().__init__()
        self.f = fenetre
        self.unite: str | None = None   # المجموعة المدرسية: وحدة واحدة أو المؤسسة كاملة
        self.externe = QVBoxLayout(self)
        self.externe.setContentsMargins(0, 0, 0, 0)
        self.contenu = None
        self.rafraichir()

    def _carte_groupe(self, etab, unites: list[str]) -> None:
        """المجموعة المدرسية: معطيات المؤسسة كاملة وزر لكل وحدة مدرسية."""
        c, cv = carte("المؤسسة")
        infos = [("المؤسسة", etab.nom_ar), ("الرمز", etab.code_etab or "—"), ("النوع", "مجموعة مدرسية"),
                 ("الجماعة", etab.commune_ar or "—"), ("المديرية الإقليمية", etab.direction_ar or "—"),
                 ("الأكاديمية", etab.academie_ar or "—"), ("الريادة", etab_srv.statut_pionnier(self.f.conn)["texte"]),
                 ("الوحدات المدرسية", str(len(unites)))]
        g = QGridLayout()
        g.setHorizontalSpacing(24)
        for k, (lib, val) in enumerate(infos):
            e = QLabel(lib)
            e.setObjectName("etiquette")
            v = QLabel(val)
            v.setStyleSheet("font-weight:600;")
            g.addWidget(e, (k // 4) * 2, k % 4)
            g.addWidget(v, (k // 4) * 2 + 1, k % 4)
        cv.addLayout(g)
        if unites:
            st = etab_srv.statut_pionnier(self.f.conn)
            pionnieres = st["unites"] if st["etat"] == "partielle" else []
            h = QHBoxLayout()
            self.boutons_unites = {}
            for nom in [None, *unites]:
                b = QPushButton("المؤسسة كاملة" if nom is None else
                                nom + (" · رائدة" if nom in pionnieres else ""))
                b.setCheckable(True)
                b.setChecked(nom == self.unite)
                if nom == self.unite:
                    b.setObjectName("principal")
                b.clicked.connect(lambda _=False, nom=nom: self.choisir_unite(nom))
                self.boutons_unites[nom] = b
                h.addWidget(b)
            h.addStretch()
            cv.addLayout(h)
        self.v.addWidget(c)

    def choisir_unite(self, unite: str | None) -> None:
        self.unite = unite
        self.rafraichir()

    def _jauges(self, ind: dict) -> None:
        """ملخص مبياني: الغياب، الهدر المدرسي، الأنشطة الموازية، والتعلمات الأساس (رائدة) أو المعدل (غيرها)."""
        c, cv = carte("ملخص المؤشرات" + (f" · {self.unite}" if self.unite else ""))
        h = QHBoxLayout()
        h.setSpacing(8)
        hd = ind["hadar"]
        from idara.services import absences as abs_srv
        dt = abs_srv.dernier_taux(self.f.conn)
        jauges = [Jauge("الحضور", dt[1] if dt else None, f"آخر شهر مُدرج: {dt[0]}" if dt else "لم يُدرج أي شهر بعد",
                        theme.SARCELLE),
                  Jauge("الهدر المدرسي", hd["taux"], f"منقطعون {hd['interrompus']} · مفصولون {hd['exclus']}", theme.ROSE),
                  Jauge("الأنشطة الموازية", ind["activites"]["taux"],
                        f"{ind['activites']['participants']} تلميذاً في الأندية", theme.VIOLET)]
        def j_maitrise(prefixe: str = "") -> list:
            return [Jauge(f"{prefixe}التعلمات الأساس: {m['matiere']}", m["taux"],
                          f"{m['maitrise']}/{m['total']} · {m['epreuve']}" if m["total"]
                          else "لا نتائج رائز بعد", theme.SARCELLE) for m in ind["maitrise"].values()]

        def j_reussite(prefixe: str = "") -> "Jauge":
            r = ind["reussite"]
            return Jauge(f"{prefixe}الحاصلون على المعدل", r["taux"],
                         f"{r['admis']}/{r['total']} · {r['source']}" if r["total"] else "لا نتائج مستوردة بعد",
                         theme.SARCELLE)

        lignes = [(None, jauges)]
        if ind.get("mixte"):
            # المؤسسة المختلطة (قرار المدير 2026-11-28): الجزآن معاً، كل جزء في سطره بعنوانه
            st = ind["statut_pionnier"]
            lignes.append(("الوحدات الرائدة: " + "، ".join(st["unites"]), j_maitrise()))
            lignes.append(("باقي الوحدات: " + "، ".join(st["autres"]), [j_reussite()]))
        elif ind["pionniere"]:
            jauges.extend(j_maitrise())
        else:
            jauges.append(j_reussite())
        self.jauges = [j for _, js in lignes for j in js]
        for titre, js in lignes:
            if titre:
                t = QLabel(titre)
                t.setObjectName("titreCarte")
                t.setWordWrap(True)
                cv.addWidget(t)
                h = QHBoxLayout()
                h.setSpacing(8)
            for j in js:
                h.addWidget(j, 1)
            if titre and len(js) < 3:
                h.addStretch(3 - len(js))
            cv.addLayout(h)
        self.v.addWidget(c)

    def _aujourdhui(self) -> None:
        """«ماذا أفعل اليوم؟» (2026-11-13): أعمال ينتظرها البرنامج من المدير، محسوبة من المعطيات."""
        from idara.services import aujourdhui as auj
        try:
            self.taches = auj.taches(self.f.conn, self.f.dossier)
        except Exception:  # noqa: BLE001 (لا يُعطَّل فتح لوحة القيادة)
            self.taches = []
        c, cv = carte("ماذا أفعل اليوم؟")
        if not self.taches:
            l = QLabel("لا شيء مستعجل اليوم.")
            l.setObjectName("etiquette")
            cv.addWidget(l)
        for t in self.taches:
            ligne = QHBoxLayout()
            l = QLabel(("• " if t["urgence"] >= 2 else "◦ ") + t["texte"])
            l.setWordWrap(True)
            if t["urgence"] >= 2:
                l.setStyleSheet(f"color:{theme.ROUGE_TEXTE}; font-weight:600;")
            ligne.addWidget(l, 1)
            if t["page"]:
                b = QPushButton("فتح")
                b.clicked.connect(lambda _=False, p=t["page"]: self.f.aller_a(p))
                ligne.addWidget(b)
            cv.addLayout(ligne)
        self.v.addWidget(c)

    def _garde(self) -> None:
        """حراسة اليوم: المناطق والأساتذة المكلفون (توجيه المدير 2026-11-15). لا تظهر إن لم يُملأ الجدول."""
        from idara.services import garde as gd
        try:
            j = gd.du_jour(self.f.conn)
        except Exception:  # noqa: BLE001
            return
        self.garde_jour = j
        if not j["lignes"] or not any(n for _, n in j["lignes"]):
            return
        c, cv = carte("حراسة اليوم" + (f" · الأسبوع {j['semaine']} من الدورة" if j["semaine"] else ""))
        g = QGridLayout()
        g.setHorizontalSpacing(24)
        for k, (zone, nom) in enumerate(j["lignes"]):
            z = QLabel(zone)
            z.setObjectName("etiquette")
            n = QLabel(nom or "غير محدد")
            n.setStyleSheet("font-weight:600;")
            g.addWidget(z, (k // 2), (k % 2) * 2)
            g.addWidget(n, (k // 2), (k % 2) * 2 + 1)
        cv.addLayout(g)
        h = QHBoxLayout()
        b = QPushButton("جدول الحراسة")
        b.clicked.connect(lambda: self.f.aller_a("جدول الحراسة"))
        h.addWidget(b)
        h.addStretch()
        cv.addLayout(h)
        self.v.addWidget(c)

    def _rappels(self) -> None:
        """التذكيرات بمحطات المقرر الوزاري والمؤسسة (اقتراح المدير 2026-11-03)."""
        try:
            r = cal_srv.rappels(self.f.conn)
        except cal_srv.ErreurCalendrier:
            r = {"en_cours": [], "a_venir": [], "en_retard": []}
        lignes = ([("فاتت", s) for s in r["en_retard"]] + [("جارية", s) for s in r["en_cours"]] +
                  [("قادمة", s) for s in r["a_venir"]])
        self.lignes_rappels = lignes
        c, cv = carte("التذكيرات")
        if not lignes:
            l = QLabel("لا محطات قريبة. كل محطات السنة في «برنامج العمل السنوي».")
            l.setObjectName("etiquette")
            cv.addWidget(l)
        for etat, s in lignes[:6]:
            ligne = QHBoxLayout()
            e = QLabel(etat)
            e.setObjectName("alerte" if etat == "فاتت" else "etiquette")
            e.setMinimumWidth(60)
            l = QLabel(f"{s.titre} · {s.periode}")
            l.setWordWrap(True)
            ligne.addWidget(e)
            ligne.addWidget(l, 1)
            if s.lien and s.lien in getattr(self.f, "emplacement", {}):
                b = QPushButton("فتح")
                b.clicked.connect(lambda _=False, c=s.lien: self.f.aller_a(c))
                ligne.addWidget(b)
            cv.addLayout(ligne)
        h = QHBoxLayout()
        b = QPushButton("برنامج العمل السنوي" + (f" (+{len(lignes) - 6})" if len(lignes) > 6 else ""))
        b.clicked.connect(lambda: self.f.aller_a("برنامج العمل"))
        h.addWidget(b)
        h.addStretch()
        cv.addLayout(h)
        self.v.addWidget(c)

    def rafraichir(self) -> None:
        if self.contenu is not None:
            self.externe.removeWidget(self.contenu)
            self.contenu.hide()
            self.contenu.setParent(None)
            self.contenu.deleteLater()
        self.contenu = QWidget()
        self.v = QVBoxLayout(self.contenu)
        self.v.setContentsMargins(40, 32, 40, 32)
        self.v.setSpacing(20)
        self.externe.addWidget(self.contenu)
        conn = self.f.conn
        a = annee_srv.annee_courante(conn)
        self.v.addWidget(entete("لوحة القيادة",
                                f"السنة الدراسية {a['libelle'] if a else '—'} · {date_longue_ar(date.today())}"))
        etab = etab_srv.lire_etablissement(conn)
        unites = etab_srv.unites(conn) if etab and etab.type_etab == "groupe" else []
        if self.unite not in unites:
            self.unite = None
        if etab and etab.type_etab == "groupe":
            self._carte_groupe(etab, unites)
        ind = tb_srv.indicateurs(conn, self.unite)
        n_eleves, n_classes, n_pers = ind["eleves"], len(ind["classes"]), ind["personnel"]
        sv = sauvegarde.lister_sauvegardes(self.f.dossier)
        derniere = sv[-1].name[len(sauvegarde.PREFIXE):len(sauvegarde.PREFIXE) + 8] if sv else ""
        derniere = f"{derniere[6:8]}/{derniere[4:6]}/{derniere[:4]}" if derniere else "لا توجد بعد"

        # بطاقات الأرقام: أيقونة وخط جانبي بلون المؤشر (اقتراح المدير 2026-11-06)
        from idara.ui.graphiques import Tuile
        grille = QGridLayout()
        grille.setSpacing(16)
        self.tuiles = []
        for i, (lib, val, note, coul, sec) in enumerate([
                ("تلاميذ يتابعون دراستهم", str(n_eleves), f"ذكور {ind['garcons']} · إناث {ind['filles']}",
                 theme.BLEU, "التلاميذ"),
                ("الأقسام", str(n_classes), "", theme.VIOLET, "التدبير التربوي"),
                ("الموظفون", str(n_pers), "دون المدير", theme.SARCELLE, "الموارد البشرية"),
                ("آخر نسخة احتياطية", derniere, f"{len(sv)} نسخة محفوظة", theme.ORANGE, "الإعدادات")]):
            t = Tuile(lib, val, coul, sec, note)
            self.tuiles.append(t)
            grille.addWidget(t, i // 2, i % 2)
        self.v.addLayout(grille)

        self._aujourdhui()
        self._garde()
        self._rappels()
        self._jauges(ind)
        # التوزيع حسب القسم
        repartition = ind["classes"]
        if repartition:
            c, cv = carte("التوزيع حسب القسم")
            maxi = max(r["n"] for r in repartition) or 1
            for r in repartition:
                ligne = QHBoxLayout()
                nom = QLabel(r["code"])
                nom.setMinimumWidth(160)
                barre = QFrame()
                barre.setFixedHeight(10)
                barre.setFixedWidth(max(4, int(420 * r["n"] / maxi)))
                barre.setStyleSheet(f"background:{theme.VERT}; border-radius:5px;")
                ligne.addWidget(nom)
                ligne.addWidget(barre)
                ligne.addWidget(QLabel(str(r["n"])))
                ligne.addStretch()
                cv.addLayout(ligne)
            self.v.addWidget(c)

        # التنبيهات المفيدة فقط
        alertes = []
        n_niv = len(imp.niveaux_a_confirmer(conn))
        if n_niv:
            alertes.append((f"مستوى {n_niv} تلميذاً بانتظار تأكيدك (أقسام مشتركة)",
                            "الاستيراد من مسار"))
        n_lieu = conn.execute(
            "SELECT COUNT(*) FROM inscription i JOIN eleve e ON e.id=i.eleve_id WHERE i.annee_id=? "
            "AND i.statut IN ('inscrit','arrive') AND e.lieu_naissance_id IS NULL",
            (a["id"] if a else -1,)).fetchone()[0]
        if n_lieu:
            alertes.append((f"مكان الازدياد غير مسجل لـ {n_lieu} تلميذ (يلزم قبل توليد وثائقهم)", None))
        if n_eleves == 0:
            alertes.append(("لا يوجد تلاميذ بعد: ابدأ باستيراد لوائح مسار", "الاستيراد من مسار"))
        if alertes:
            c, cv = carte("تنبيهات")
            for texte, cible in alertes:
                ligne = QHBoxLayout()
                l = QLabel(texte)
                l.setWordWrap(True)
                ligne.addWidget(l, 1)
                if cible:
                    b = QPushButton("فتح")
                    b.clicked.connect(lambda _=False, c=cible: self.f.aller_a(c))
                    ligne.addWidget(b)
                cv.addLayout(ligne)
            self.v.addWidget(c)
        self.v.addStretch()
        # المحتوى أطول من النافذة: حد أدنى للارتفاع حتى لا تُضغط البطاقات (المؤشرات ومعطيات المؤسسة) داخل التمرير
        self.v.activate()
        self.contenu.setMinimumHeight(self.v.totalMinimumSize().height())


class PageEtablissement(QWidget):
    def __init__(self, fenetre: "FenetrePrincipale"):
        super().__init__()
        self.f = fenetre
        v = QVBoxLayout(self)
        v.setContentsMargins(40, 32, 40, 32)
        v.setSpacing(20)
        v.addWidget(entete("إعداد المؤسسة", "أي تعديل هنا يظهر في كل الوثائق الجديدة."))
        self.f_etab, self.f_dir, self.f_id = FormEtablissement(), FormDirecteur(), FormIdentite()
        for titre, form in (("المؤسسة", self.f_etab), ("المدير", self.f_dir),
                            ("الهوية البصرية للوثائق", self.f_id)):
            c, cv = carte(titre)
            cv.addWidget(form)
            v.addWidget(c)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        v.addWidget(self.message)
        h = QHBoxLayout()
        b = QPushButton("حفظ التعديلات")
        b.setObjectName("principal")
        b.clicked.connect(self.enregistrer)
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        # مظهر البرنامج (اقتراح المدير 2026-11-06)
        c, cv = carte("مظهر البرنامج")
        hb = QHBoxLayout()
        self.choix_theme = QComboBox()
        for k, lib in theme.NOMS_THEMES.items():
            self.choix_theme.addItem(lib, k)
        self.choix_theme.setCurrentIndex(max(0, self.choix_theme.findData(theme.THEME_ACTUEL)))
        self.choix_theme.currentIndexChanged.connect(lambda _: self.f.appliquer_theme(self.choix_theme.currentData()))
        l = QLabel("يُطبَّق فوراً ويُحفظ لهذا الحاسوب.")
        l.setObjectName("etiquette")
        hb.addWidget(self.choix_theme)
        hb.addWidget(l)
        hb.addStretch()
        cv.addLayout(hb)
        # شكل أزرار التنقل أعلى الصفحات (مقترحات 2026-12-03)
        from idara.ui.palettes import STYLES_BOUTONS
        hb = QHBoxLayout()
        self.choix_boutons = QComboBox()
        self.choix_boutons.addItem("أزرار التنقل: حسب المظهر", None)
        for k, lib in STYLES_BOUTONS.items():
            self.choix_boutons.addItem(f"أزرار التنقل: {lib}", k)
        self.choix_boutons.setCurrentIndex(max(0, self.choix_boutons.findData(theme.STYLE_BOUTONS)))
        self.choix_boutons.currentIndexChanged.connect(
            lambda _: self.f.appliquer_style_boutons(self.choix_boutons.currentData()))
        hb.addWidget(self.choix_boutons)
        hb.addStretch()
        cv.addLayout(hb)
        # الوضع الداكن وحجم الخط (طلب المدير 2026-12-01)
        from PySide6.QtWidgets import QCheckBox

        from idara.ui import affichage
        sombre, echelle = affichage.lire_preferences(config_srv.lire_config())
        hb = QHBoxLayout()
        self.choix_sombre = QCheckBox("الوضع الداكن")
        self.choix_sombre.setChecked(sombre)
        self.choix_echelle = QComboBox()
        for lib, e in affichage.ECHELLES.items():
            self.choix_echelle.addItem(f"حجم الخط: {lib}", e)
        self.choix_echelle.setCurrentIndex(max(0, next((i for i, e in enumerate(affichage.ECHELLES.values())
                                                        if abs(e - echelle) < 1e-3), 1)))
        self.b_affichage = QPushButton("تطبيق وإعادة التشغيل")
        self.b_affichage.clicked.connect(lambda: self.appliquer_affichage())
        self.l_affichage = QLabel("يُطبَّق الوضع الداكن وحجم الخط عند إعادة تشغيل البرنامج.")
        self.l_affichage.setObjectName("etiquette")
        for x in (self.choix_sombre, self.choix_echelle, self.b_affichage, self.l_affichage):
            hb.addWidget(x)
        hb.addStretch()
        cv.addLayout(hb)
        v.addWidget(c)
        from idara.ui.vidage_ui import carte_parametres
        v.addWidget(carte_parametres(self.f, self.message))
        # تصفير البرنامج (طلب المدير 2026-11-04)
        c, cv = carte("تصفير البرنامج")
        l = QLabel("يحذف كل ما أُدخل في البرنامج: معطيات المؤسسة والمدير، التلاميذ، الموظفون، الرخص، الجمعيات، "
                   "المجالس، النتائج، المحطات المحلية، القوالب المعدّلة والهوية البصرية، والوثائق المولَّدة. "
                   "يعود البرنامج بعدها إلى مساعد الإعداد الأول.\n"
                   "قبل الحذف تُحفظ نسخة كاملة في مجلد النسخ الاحتياطية، ويمكن استرجاعها من مساعد الإعداد "
                   "(«استيراد نسخة»).")
        l.setWordWrap(True)
        cv.addWidget(l)
        hb = QHBoxLayout()
        self.b_reinit = QPushButton("تصفير البرنامج…")
        self.b_reinit.setObjectName("danger")
        self.b_reinit.setIcon(icones.corbeille())
        self.b_reinit.clicked.connect(lambda: self.f.reinitialiser())
        hb.addWidget(self.b_reinit)
        hb.addStretch()
        cv.addLayout(hb)
        v.addWidget(c)
        v.addStretch()
        self.charger()

    def appliquer_affichage(self, redemarrer: bool = True) -> None:
        config_srv.ecrire_config(mode_sombre=self.choix_sombre.isChecked(),
                                 echelle_police=self.choix_echelle.currentData())
        if not redemarrer:
            return
        import sys

        from PySide6.QtCore import QProcess
        from PySide6.QtWidgets import QApplication
        args = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
        self.f.close()   # النسخة الاحتياطية وإغلاق القاعدة قبل فتح النسخة الجديدة
        QProcess.startDetached(sys.executable, args)
        QApplication.quit()

    def rafraichir(self) -> None:
        """عند فتح الصفحة: تُقرأ القيم المحفوظة (قد تكون صفحة أخرى غيّرتها، مثل وسط المؤسسة)."""
        self.charger()

    def charger(self) -> None:
        conn = self.f.conn
        e = etab_srv.lire_etablissement(conn)
        if e:
            st = etab_srv.statut_pionnier(conn)
            self.f_etab.remplir(e, etab_srv.unites(conn), st["unites"] if st["etat"] != "aucune" else None)
            self.f_id.remplir(e)
        d = etab_srv.directeur_actuel(conn)
        if d:
            self.f_dir.remplir(d)

    def enregistrer(self) -> None:
        conn = self.f.conn
        try:
            e = self.f_etab.lire(etab_srv.lire_etablissement(conn))
            logo, filigrane = self.f_id.appliquer(e)
            if logo:
                e.logo_path = etab_srv.importer_image(self.f.dossier, logo, "logo")
            if filigrane:
                e.filigrane_path = etab_srv.importer_image(self.f.dossier, filigrane, "filigrane")
            if self.f_id.mode_pied() == "image":
                if self.f_id.pied_image.valeur():
                    e.pied_image_path = etab_srv.importer_image(self.f.dossier, self.f_id.pied_image.valeur(), "pied")
                elif not e.pied_image_path:
                    raise ErreurValidation("اختر صورة التذييل، أو اختر «نص».")
            else:
                e.pied_image_path = ""
            e.valider()
            d = self.f_dir.lire()
            d.valider()
            pionnieres = self.f_etab.liste_unites_pionnieres()
            etab_srv.enregistrer_etablissement(conn, e)
            etab_srv.enregistrer_directeur(conn, d)
            if e.type_etab == "groupe":
                toutes = etab_srv.definir_unites(conn, self.f_etab.liste_unites())
                etab_srv.definir_unites_pionnieres(conn, (pionnieres or toutes) if e.est_pionniere else [])
        except ErreurValidation as ex:
            self.message.setObjectName("erreur")
            self.message.setText(str(ex))
        else:
            self.message.setObjectName("info")
            self.message.setText("حُفظت التعديلات.")
            self.f.rafraichir_entete()
            self.f_id.remplir(e)
        self.message.setStyleSheet("")
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.show()


class PageAVenir(QWidget):
    """قسم مخطط له: ما سيضمه، وما يلزم من المدير لإنجازه."""

    def __init__(self, titre: str, contenu: list[str], besoins: list[str]):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(40, 32, 40, 32)
        v.setSpacing(16)
        v.addWidget(entete(titre, "قسم مخطط له، لم يُبرمج بعد."))
        for t, lignes in (("ما سيضمه", contenu), ("ما أحتاجه منك لإنجازه", besoins)):
            if not lignes:
                continue
            c, cv = carte(t)
            for x in lignes:
                l = QLabel("•  " + x)
                l.setWordWrap(True)
                cv.addWidget(l)
            v.addWidget(c)
        v.addStretch()


# الأقسام الرئيسية وفروعها (ترتيب المدير 2026-11-03). كل فرع: (اسم الصفحة الداخلي، العنوان في القائمة).
# الفروع غير المبرمجة بعد تفتح صفحة «قريباً» (A_VENIR). تظهر الفروع تحت القسم عند الضغط عليه وتختفي بالضغطة الثانية.
# الموارد البشرية أضافها المدير بعد ذلك (2026-11-03). المراسلات والإعدادات لم تردا في ترتيبه، فأُبقيتا بعده
# حتى لا تضيع وظائفهما.
SECTIONS = [
    ("القيادة والتدبير", [("لوحة القيادة", "لوحة القيادة"), ("مفكرة المدير", "مفكرة المدير"),
                          ("روابط مهمة", "روابط المنصات المهمة"), ("شاشة العرض", "شاشة العرض"),
                          ("الإحصائيات", "إحصائيات المؤسسة"),
                          ("برنامج العمل", "برنامج العمل السنوي والتذكيرات"),
                          ("أداء المؤسسة", "الأداء العام للمؤسسة"),
                          ("تتبع الغياب", "تتبع الغياب"), ("مجالس المؤسسة", "مجالس المؤسسة"),
                          ("السبورة المرجعية", "السبورة المرجعية")]),
    ("التلاميذ", [("التلاميذ", "وثائق التلاميذ"), ("بطاقة التلميذ", "بطاقة التلميذ: تتبع المسار"),
                  ("حركية التلاميذ", "حركية التلاميذ"),
                  ("تتبع السلوك", "تتبع سلوكات التلاميذ"),
                  # طلب المدير 2026-12-01: الإنذار المبكر للهدر (فكرة من Le Gestionnaire 1.9.8)
                  ("الإنذار المبكر للهدر", "الإنذار المبكر للهدر المدرسي"),
                  ("أولياء الأمور", "معلومات أولياء الأمور"),
                  ("النقل المدرسي", "النقل المدرسي"), ("الصحة والسلامة", "الصحة والسلامة المدرسية"),
                  ("التلاميذ القدامى", "التلاميذ القدامى (ما قبل مسار)"), ("الاستيراد من مسار", "الاستيراد من مسار")]),
    ("الموارد البشرية", [("الموارد البشرية", "معلومات الأطر"), ("تدبير الفائض", "تدبير الفائض"),
                         ("الرخص", "الرخص"), ("محاضر الموارد البشرية", "المحاضر"),
                         ("طلبات الموظفين", "طلبات الموظفين والورقة الشخصية"),
                         ("الأعوان", "أعوان الحراسة والنظافة"),
                         ("ملفات الأساتذة", "طلب ملف أستاذ وإرساله"),
                         # طلب المدير 2026-11-28: ترقية الأساتذة، كل فئة في صفحة
                         ("الترقية في الرتبة", "الترقية في الرتبة"),
                         ("الترقية بالاختيار", "الترقية في الدرجة بالاختيار"),
                         ("الامتحان المهني", "الامتحان المهني")]),
    ("التدبير التربوي", [("التنظيم التربوي", "التنظيم التربوي"), ("الدعم التربوي", "الدعم التربوي"),
                         ("استعمالات الزمن", "استعمالات الزمن"), ("جدول الحراسة", "جدول الحراسة")]),
    # طلب المدير 2026-11-19: «المدرسة الرائدة» مكون مستقل بمكونات فرعية، و«تتبع التعلمات الأساس» ضمنه
    ("المدرسة الرائدة", [("نتائج الريادة", "تتبع النتائج"), ("التعلمات الأساس", "تتبع التعلمات الأساس"),
                         ("تواصل الريادة", "التواصل: الأيام التواصلية والأبواب المفتوحة"),
                         ("مؤشرات الريادة", "المؤشرات العامة"), ("الريادة", "شارة الريادة")]),
    ("الحياة المدرسية", [("الأندية والأنشطة", "الأندية والأنشطة"),
                         ("خليتا اليقظة والإنصات", "خليتا اليقظة والإنصات"),
                         ("التحفيز والتشجيع", "التحفيز والتشجيع"), ("الانفتاح والشراكة", "الانفتاح والشراكة"),
                         ("الإعلام والتواصل", "الإعلام والتواصل")]),
    ("التدبير المالي والمادي", [("التسجيلات", "تدبير التسجيلات"), ("الجرد", "الجرد"),
                                ("إعارة الوسائل التعليمية والتجهيزات", "إعارة الوسائل التعليمية والتجهيزات"),
                                ("جمعية دعم مدرسة النجاح", "جمعية دعم مدرسة النجاح"),
                                ("الجمعية الرياضية", "الجمعية الرياضية"),
                                ("جمعية تنمية التعاون المدرسي", "جمعية تنمية التعاون المدرسي"),
                                ("البنية المادية", "البنية المادية"), ("السكنيات", "تدبير السكنيات"),
                                ("الوثائق القانونية للجمعيات", "الوثائق القانونية للجمعيات")]),
    ("التقييم", [("المراقبة المستمرة", "المراقبة المستمرة"), ("الامتحان", "الامتحان"),
                 ("استثمار النتائج", "استثمار النتائج"), ("مجالس الأقسام", "المحاضر: مجالس الأقسام")]),
    # طلب المدير 2026-11-19: حُذفت «محاضر نهاية الأسدوس» لأنها متضمنة في محاضر مجالس الأقسام
    ("مشروع المؤسسة", [("مشروع المؤسسة", "تتبع مشروع المؤسسة المندمج"),
                       ("فريق القيادة", "فريق القيادة ومحاضر المشروع")]),
    ("تسليم المهام", [("تسليم المهام", "تسليم المهام")]),
    ("المراسلات", [("سجل الصادر", "سجل الصادر")]),
    ("الإعدادات", [("إعداد المؤسسة", "المؤسسة"), ("الوثائق", "نماذج الوثائق"),
                   ("دليل الاستخدام", "كيفية استخدام البرنامج"),
                   ("التواصل", "التواصل مع صاحب البرنامج")]),
]
A_VENIR = {
    "المراقبة المستمرة": (
        ["تتبع إنجاز فروض المراقبة المستمرة حسب الأقسام والمواد، ومسك النقط في مسار."],
        ["تصدير النقط من مسار أو نموذج جدولة الفروض الذي تعتمدونه."]),
    "الامتحان": (
        ["تدبير الامتحان الموحد المحلي: الاستدعاءات، ترقيم الطاولات، لوائح الحراسة، المحاضر."],
        ["نماذج وثائق الامتحان المعتمدة في مديريتكم."]),
    "استثمار النتائج": (
        ["تحليل نتائج المراقبة المستمرة والامتحان حسب المستويات والمواد، وتحديد حاجيات الدعم."],
        ["نموذج تقرير استثمار النتائج الذي تعتمدونه إن وُجد."]),
}


class PagesParesseuses(dict):
    """اسم الصفحة ← الصفحة، تُبنى عند أول قراءة. «in» و len لا يبنيان شيئاً."""

    def __init__(self, fenetre):
        super().__init__({nom: None for nom in fenetre.attr_page})
        self.f = fenetre

    def __getitem__(self, nom):
        return getattr(self.f, self.f.attr_page[nom])

    def get(self, nom, defaut=None):
        return self[nom] if nom in self.f.attr_page else defaut

    def items(self):
        return [(n, self[n]) for n in self.f.attr_page]

    def values(self):
        return [self[n] for n in self.f.attr_page]


def _programmes(fils, pages) -> list[str]:
    return [n for n, _ in fils if n in pages]


class BoutonNav(QPushButton):
    """زر قسم رئيسي: الأيقونة ثم العنوان محاذيين لليمين بتخطيط صريح (محاذاة النص في Qt تنعكس مع RTL)،
    وعلامة الفتح للأقسام ذات الفروع."""

    def __init__(self, section: str, libelle: str, deroulant: bool = False, nb: int = 0):
        super().__init__()
        self.setObjectName("nav")
        self.setCheckable(not deroulant)
        self.deroulant = deroulant
        self.actif = False
        self._icone = icones.icone(section)
        self.setMinimumHeight(54)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 4, 10, 4)
        h.setSpacing(12)
        self.l_icone = QLabel()
        self.l_icone.setPixmap(icones.tuile(section))   # الأيقونة داخل مربع بلون القسم (2026-11-06)
        self.l_icone.setFixedSize(QSize(38, 38))
        self.l_texte = QLabel(libelle)
        self.l_texte.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        self.l_texte.setWordWrap(True)
        self.l_badge = QLabel(str(nb) if nb > 1 else "")   # عدد الصفحات الفرعية
        self.l_badge.setObjectName("badge")
        self.l_fleche = QLabel()
        self.l_fleche.setFixedSize(QSize(14, 14))
        if deroulant:
            self.l_fleche.setPixmap(icones.chevron(False, theme.NAV_TEXTE2))
        for w in (self.l_icone, self.l_texte, self.l_badge, self.l_fleche):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.l_icone)   # في RTL أول عنصر يكون في أقصى اليمين
        h.addWidget(self.l_texte, 1)
        h.addWidget(self.l_badge)
        h.addWidget(self.l_fleche)
        self.l_badge.setVisible(nb > 1)   # بعد الإضافة (لا نوافذ طارئة)
        self.l_fleche.setVisible(deroulant)
        self.toggled.connect(lambda c: self.marquer(c))
        self.marquer(False)

    def marquer(self, actif: bool) -> None:
        """القسم الذي فيه الصفحة المفتوحة: عنوانه بخط عريض."""
        self.actif = actif
        couleur = (theme.NAV_ACCENT if self.deroulant else theme.NAV_TEXTE_ACTIF) if actif else theme.NAV_TEXTE
        self.l_texte.setStyleSheet(f"color:{couleur}; font-weight:{700 if actif else 600}; background:transparent;")

    def ouvrir(self, ouvert: bool) -> None:
        if self.deroulant:
            self.l_fleche.setPixmap(icones.chevron(ouvert, theme.NAV_TEXTE2))

    def text(self) -> str:  # noqa: D401
        return self.l_texte.text()

    def icon(self):
        return self._icone


class BoutonSous(QPushButton):
    """فرع تحت قسم رئيسي، بإزاحة تحت عنوانه."""

    def __init__(self, libelle: str):
        super().__init__()
        self.setObjectName("sousnav")
        self.setCheckable(True)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 48, 0)
        self.l_texte = QLabel(libelle)
        self.l_texte.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        self.l_texte.setWordWrap(True)
        self.l_texte.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.l_texte, 1)
        self.toggled.connect(self._etat)
        self._etat(False)

    def _etat(self, coche: bool) -> None:
        self.l_texte.setStyleSheet(f"color:{theme.NAV_TEXTE_ACTIF if coche else theme.NAV_TEXTE2}; "
                                   f"font-weight:{600 if coche else 400}; background:transparent;")

    def text(self) -> str:  # noqa: D401
        return self.l_texte.text()


def normaliser_recherche(t: str) -> str:
    """للبحث في أسماء الصفحات: دون تشكيل، الهمزات ألف، التاء المربوطة هاء، ودون «ال» التعريف."""
    import re
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي")):
        t = t.replace(a, b)
    mots = []
    for m in t.split():
        if m.startswith("وال") and len(m) > 4:
            m = m[3:]
        elif m.startswith("ال") and len(m) > 3:
            m = m[2:]
        mots.append(m)
    return " ".join(mots)


# كلمات إضافية للبحث (ما يكتبه المدير قد لا يكون في اسم الصفحة)
MOTS_CLES = {"ملفات الأساتذة": "طلب إرسال ملف إداري تربوي أستاذ التحاق مغادرة",
             "بطاقة التلميذ": "مسار تطور مستوى رائز قبلي بعدي مراحل مبيان tarl isa",
             "الرخص": "إجازة رخصة مرض ولادة رضاعة", "الموارد البشرية": "أساتذة أستاذ موظفين أطر xml",
             "الامتحان": "امتحان موحد إشهادي سادس",
             "التلاميذ": "تلميذ بحث شهادة مدرسية وثائق", "الاستيراد من مسار": "مسار لوائح استيراد",
             "برنامج العمل": "مقرر عطل عطلة تذكير محطات", "تتبع الغياب": "غياب متغيبون نسبة", "إعداد المؤسسة": "إعدادات شعار مظهر تصفير ترويسة",
             "جمعية دعم مدرسة النجاح": "مالية مداخيل مصاريف بنك صرف سند الطلب اتفاقية عروض أثمان ممون فاتورة", "التسجيلات": "تأمين واجبات تسجيل رياضية تعاون",
             "الجمعية الرياضية": "انخراط تحويل حصص جامعة رياضة مدرسية شهادة نفقة محضر استخلاص",
             "الترقية في الرتبة": "ترقية رتبة نسق سريع متوسط بطيء استثنائية",
             "الترقية بالاختيار": "ترقية درجة اختيار ممتازة أولى حصيص أقدمية اعتبارية",
             "الامتحان المهني": "ترقية امتحان الكفاءة المهنية مهني نقطة مهنية نموذج",
             "جمعية تنمية التعاون المدرسي": "تعاونية اشتراك تحويل حصص فرع إقليمي شهادة نفقة مجالات صرف", "مجالس الأقسام": "مجلس قسم محضر مداولات نتائج نقط نهاية الأسدوس",
             "التنظيم التربوي": "بنية تربوية توزيع", "تدبير الفائض": "فائض خصاص",
             "الدعم التربوي": "دعم متعثرين تعثر معالجة سجل",
             "مشروع المؤسسة": "مشروع مؤشرات عمليات خطة العمل مسار حصيلة",
             "محاضر الموارد البشرية": "محضر التحاق دخول خروج توقيع",
             "تسليم المهام": "محضر تسليم المهام المدير الجديد السابق مفاتيح أختام بنايات",
             "الجرد": "جرد ممتلكات تجهيزات سجل الجرد فاتورة محو",
             "إعارة الوسائل التعليمية والتجهيزات": "إعارة استعارة إرجاع وسائل تعليمية تجهيزات سجل الإعارة",
             "الإنذار المبكر للهدر": "هدر انقطاع إنذار مبكر غياب تلميذ مكرر تأخر دراسي مهددون",
             "السكنيات": "سكن سكنية مسكن إداري وظيفي تباري إسناد نقط مذكرة 40 معاينة إفراغ",
             "البنية المادية": "حجرات مباني ملاعب مراحيض مرافق صحية بنايات إعاقة",
             "أولياء الأمور": "ولي الأب الأم هاتف وصاية آباء",
             "السبورة المرجعية": "سبورة لوحات بطاقة معلومات المؤسسة خلايا يقظة إنصات استعمال الزمن الجماعي",
             "الوثائق القانونية للجمعيات": "تجديد المكتب جمع عام محضر تصريح آباء نجاح رياضية تعاونية",
             "جدول الحراسة": "حراسة استراحة دخول خروج منطقة مناطق مذكرة داخلية اليوم", "النقل المدرسي": "حافلة سائق دوار نقل",
             "استعمالات الزمن": "جدول الحصص حصيص مواد توقيت استعمال الزمن",
             "الصحة والسلامة": "حادثة حوادث مدرسية تصريح تأمين إصابة فحص طبي تلقيح بصر أسنان",
             "طلبات الموظفين": "إذن بالتغيب أبوة زواج فحص طبي مضاد ورقة شخصية",
             "الأعوان": "عون حارس منظفة طباخة شركة مناولة حصيلة شهرية جدول الخدمة",
             "خليتا اليقظة والإنصات": "خلية يقظة إنصات مصالحة وساطة رصد مواكبة حالات محضر",
             "التحفيز والتشجيع": "شهادة تقديرية شواهد معرض تفوق تهنئة تشجيع لوحة الشرف متفوقين",
             "الانفتاح والشراكة": "شراكة اتفاقية شريك جمعية جماعة",
             "الإعلام والتواصل": "إعلان مزخرف ملصق استدعاء أولياء الأمور جمع عام أبواب مفتوحة لقاء تواصلي بلاغ",
             "فريق القيادة": "فريق قيادة المشروع محضر تشكيل مصادقة مجلس التدبير"}


class BarreLaterale(QFrame):
    """الشريط الجانبي: تدرّج لون المظهر مع زليج خافت (اقتراح المدير 2026-11-06)."""

    def paintEvent(self, ev):
        from PySide6.QtGui import QColor, QLinearGradient, QPainter
        from idara.ui.zellige import dessiner_etoile
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(theme.NAV_FOND))
        g.setColorAt(1, QColor(theme.NAV_FOND2))
        p.fillRect(self.rect(), g)
        if theme.NAV_SOMBRE:
            p.setRenderHint(QPainter.Antialiasing)
            p.setOpacity(0.07)
            for y in range(0, self.height() + 64, 64):
                for x in range(0, self.width() + 64, 64):
                    dessiner_etoile(p, x + 32, y + 32, 14, theme.NAV_MOTIF, pleine=False)
        p.end()
        super().paintEvent(ev)


def dc_identite(conn, dossier):
    from idara.services.documents import identite
    return identite(conn, dossier)


class FenetrePrincipale(QMainWindow):
    reinitialisation = Signal(object)   # مسار النسخة المأخوذة قبل التصفير
    progression = None   # شريط شاشة الترحيب (تضعه app.main): progression(قيمة، نص)

    def _progres(self, v: float, texte: str) -> None:
        if FenetrePrincipale.progression is not None:
            try:
                FenetrePrincipale.progression(v, texte)
            except Exception:  # noqa: BLE001
                pass

    def __init__(self, dossier: DossierDonnees):
        super().__init__()
        self.dossier = dossier
        self.conn = ouvrir_base(dossier.base)
        # العلامة المائية في كل وثيقة يبنيها البرنامج (طلب المدير 2026-11-30)
        from idara.services import docs_association as _da
        _da.fournisseur_filigrane = lambda: dc_identite(self.conn, self.dossier)[1]
        self.setWindowTitle(f"{NOM_APPLICATION} {__version__}")
        self.resize(1280, 800)

        centre = QWidget()
        centre.setObjectName("fond")
        h = QHBoxLayout(centre)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        # تسريع التشغيل (طلب المدير 2026-11-21): الصفحات تُبنى عند أول فتح لها لا كلها عند الإقلاع.
        # self.page_x يبنيها عند أول طلب (__getattr__)، و self.pages قاموس كسول بأسماء الصفحات.
        cs = icones.COULEURS

        def registres(titre, sous, cles, couleur, **kw):
            return lambda: PageRegistres(self, titre, sous, cles, couleur, **kw)

        # استيراد صريح (لا importlib) حتى يضمّ PyInstaller الوحدات في النسخة المثبتة (بلاغ المدير 2026-11-21)
        from idara.ui import (page_contact, page_dossier_prof, page_ecran, page_fiche_eleve, page_liens,
                              page_logements, page_memo, page_pionniere, page_tahfiz)
        modules = {"page_contact": page_contact, "page_dossier_prof": page_dossier_prof, "page_ecran": page_ecran,
                   "page_fiche_eleve": page_fiche_eleve, "page_liens": page_liens, "page_logements": page_logements,
                   "page_memo": page_memo, "page_pionniere": page_pionniere, "page_tahfiz": page_tahfiz}

        def importer(module, classe):
            return lambda: getattr(modules[module], classe)(self)

        def achats():
            return self.page_asso.achats   # الصرف داخل صفحة الجمعية (طلب المدير 2026-11-20)

        def asso():
            p = PageAssociations(self)
            p.choisir_onglet(0)
            return p

        self._fabriques = {
            "tableau": lambda: PageTableauBord(self), "page_etab": lambda: PageEtablissement(self),
            "page_eleves": lambda: PageEleves(self), "page_anciens": lambda: PageAnciens(self),
            "page_import": lambda: PageImport(self), "page_mouvements": lambda: PageMouvements(self),
            "page_comportement": lambda: PageComportement(self), "page_conseils": lambda: PageConseils(self),
            "page_asso": asso, "page_achats": achats, "page_conseils_etab": lambda: PageConseilsEtab(self),
            # وثائق المدير 2026-11-24: الجمعية الرياضية والتعاونية المدرسية (الاستخلاص والتحويلات والمالية)
            "page_tarqiya_rang": lambda: PageTarqiya(self, "rang"),
            "page_tarqiya_choix": lambda: PageTarqiya(self, "choix"),
            "page_tarqiya_examen": lambda: PageTarqiya(self, "examen"),
            "page_asso_sport": lambda: PageAssociations(self, "sportive"),
            "page_asso_coop": lambda: PageAssociations(self, "cooperative"),
            "page_perf": lambda: PagePerformance(self), "page_tarl": lambda: PageTarl(self),
            "page_vie": lambda: PageVieScolaire(self), "page_riyada": lambda: PageRiyada(self),
            "page_resultats_pionniere": importer("page_pionniere", "PageResultatsPionniere"),
            "page_comm_pionniere": importer("page_pionniere", "PageCommunicationPionniere"),
            "page_ind_pionniere": importer("page_pionniere", "PageIndicateursPionniere"),
            "page_logements": importer("page_logements", "PageLogements"),
            "page_memo": importer("page_memo", "PageMemo"), "page_contact": importer("page_contact", "PageContact"),
            "page_liens": importer("page_liens", "PageLiens"),
            "page_ecran": importer("page_ecran", "PageEcran"),
            "page_fiche_eleve": importer("page_fiche_eleve", "PageFicheEleve"),
            "page_dossier_prof": importer("page_dossier_prof", "PageDossierProf"),
            "page_tanzim": lambda: PageTanzim(self), "page_examen": lambda: PageExamen(self),
            "page_rh": lambda: PagePersonnel(self), "page_conges": lambda: PageConges(self),
            "page_fa": lambda: PageFa(self), "page_sortants": lambda: PageSortants(self),
            "page_docs": lambda: PageDocuments(self), "page_calendrier": lambda: PageCalendrier(self),
            "page_guide": lambda: PageGuide(self), "page_stats": lambda: PageStatistiques(self),
            "page_inscriptions": lambda: PageInscriptions(self), "page_absences": lambda: PageAbsences(self),
            "page_soutien": lambda: PageSoutien(self), "page_projet": lambda: PageProjet(self),
            "page_pv_rh": lambda: PagePvRh(self), "page_passation": lambda: PagePassation(self),
            "page_inventaire": lambda: PageInventaire(self), "page_emprunts": lambda: PageEmprunts(self), "page_inzar": lambda: PageInzar(self), "page_structure": lambda: PageStructure(self),
            "page_parents": lambda: PageParents(self), "page_sabboura": lambda: PageSabboura(self),
            "page_asso_legal": lambda: PageAssoLegal(self), "page_garde": lambda: PageGarde(self),
            "page_transport": lambda: PageTransport(self), "page_emplois": lambda: PageEmplois(self),
            "page_sante": registres(
                "الصحة والسلامة المدرسية", "أضف الحادثة من نافذة منبثقة، وتابع وضعية ملف كل حادثة (هل "
                "أُرسل؟)، واطلع على ملفها كاملاً من الزر أمامها. والفحوصات الطبية للتلاميذ ونتائجها.",
                ["accidents", "examens_medicaux"], cs["التلاميذ"], fenetres=True),
            "page_demandes": registres(
                "طلبات الموظفين والورقة الشخصية", "الطلبات التي لا يغطيها ملف «الرخص»، والورقة الشخصية لكل "
                "موظف(ة). صياغة الطلبات عامة: راجعها في Word قبل التوقيع.", ["demandes"], cs["الموارد البشرية"]),
            "page_agents": registres(
                "أعوان الحراسة والنظافة", "بطاقات الأعوان والشركات المشغلة، وجدول الخدمة، وتقييم الخدمة الشهري.",
                ["agents", "suivi_agents"], cs["الموارد البشرية"]),
            "page_cellules": registres(
                "خليتا اليقظة والإنصات", "تركيبة الخليتين، اجتماعاتهما، والحالات المرصودة وما اتُّخذ فيها.",
                ["cellule_membres", "cellule_reunions", "cellule_cas"], cs["الحياة المدرسية"], fenetres=True),
            "page_tahfiz": lambda: page_tahfiz.PageTahfiz(self, cs["الحياة المدرسية"]),
            "page_partenariats": registres(
                "الانفتاح والشراكة", "", ["partenariats"], cs["الحياة المدرسية"], fenetres=True),
            "page_annonces": lambda: PageCommunication(self, cs["الحياة المدرسية"]),
            "page_equipe": registres(
                "فريق القيادة ومحاضر المشروع", "أعضاء فريق قيادة مشروع المؤسسة المندمج، ومحضر تشكيله، ومحضر "
                "مصادقة مجلس التدبير.", ["equipe"], cs["مشروع المؤسسة"]),
        }
        # سجلات كل صفحة سجلات (لعدّادات الرحاب دون بناء الصفحة)
        self.cles_pages = {"الصحة والسلامة": ["accidents", "examens_medicaux"], "طلبات الموظفين": ["demandes"],
                           "الأعوان": ["agents", "suivi_agents"],
                           "خليتا اليقظة والإنصات": ["cellule_membres", "cellule_reunions", "cellule_cas"],
                           "التحفيز والتشجيع": ["tahfiz"], "الانفتاح والشراكة": ["partenariats"],
                           "فريق القيادة": ["equipe"]}
        self.attr_page = {
            "الصحة والسلامة": "page_sante", "طلبات الموظفين": "page_demandes", "الأعوان": "page_agents",
            "خليتا اليقظة والإنصات": "page_cellules", "التحفيز والتشجيع": "page_tahfiz",
            "الانفتاح والشراكة": "page_partenariats", "الإعلام والتواصل": "page_annonces",
            "فريق القيادة": "page_equipe", "لوحة القيادة": "tableau", "برنامج العمل": "page_calendrier",
            "التلاميذ": "page_eleves", "بطاقة التلميذ": "page_fiche_eleve", "ملفات الأساتذة": "page_dossier_prof",
            "التلاميذ القدامى": "page_anciens", "حركية التلاميذ": "page_mouvements",
            "تتبع السلوك": "page_comportement", "مجالس الأقسام": "page_conseils",
            "جمعية دعم مدرسة النجاح": "page_asso", "مجالس المؤسسة": "page_conseils_etab",
            "الجمعية الرياضية": "page_asso_sport", "جمعية تنمية التعاون المدرسي": "page_asso_coop",
            "الترقية في الرتبة": "page_tarqiya_rang", "الترقية بالاختيار": "page_tarqiya_choix",
            "الامتحان المهني": "page_tarqiya_examen",
            "أداء المؤسسة": "page_perf", "التعلمات الأساس": "page_tarl", "الأندية والأنشطة": "page_vie",
            "الريادة": "page_riyada", "نتائج الريادة": "page_resultats_pionniere",
            "تواصل الريادة": "page_comm_pionniere", "مؤشرات الريادة": "page_ind_pionniere",
            "مفكرة المدير": "page_memo", "السكنيات": "page_logements", "التواصل": "page_contact",
            "روابط مهمة": "page_liens", "شاشة العرض": "page_ecran", "التنظيم التربوي": "page_tanzim", "الامتحان": "page_examen",
            "الاستيراد من مسار": "page_import", "الموارد البشرية": "page_rh", "الرخص": "page_conges",
            "تدبير الفائض": "page_fa", "سجل الصادر": "page_sortants", "إعداد المؤسسة": "page_etab",
            "الوثائق": "page_docs", "دليل الاستخدام": "page_guide", "الإحصائيات": "page_stats",
            "التسجيلات": "page_inscriptions", "تتبع الغياب": "page_absences", "الدعم التربوي": "page_soutien",
            "مشروع المؤسسة": "page_projet", "محاضر الموارد البشرية": "page_pv_rh",
            "تسليم المهام": "page_passation", "الجرد": "page_inventaire",
            "إعارة الوسائل التعليمية والتجهيزات": "page_emprunts", "الإنذار المبكر للهدر": "page_inzar", "البنية المادية": "page_structure",
            "أولياء الأمور": "page_parents", "السبورة المرجعية": "page_sabboura",
            "الوثائق القانونية للجمعيات": "page_asso_legal", "جدول الحراسة": "page_garde",
            "النقل المدرسي": "page_transport", "استعمالات الزمن": "page_emplois"}
        self.pages = PagesParesseuses(self)
        self._progres(0.65, "إعداد الصفحات…")
        self.emplacement = {}   # اسم الصفحة ← رقمها في الكومة
        self.section_de = {}    # اسم الصفحة ← رقم القسم الرئيسي
        self.pile = QStackedWidget()
        self.zones_pages: dict[str, QScrollArea] = {}
        for i, (titre, fils) in enumerate(SECTIONS):
            for nom, lib in fils:
                if nom in self.pages:
                    deja = self.page_construite(nom)
                    w = page_defilante(self.pages[nom] if deja else QWidget())   # تُبنى عند أول فتح
                    self.zones_pages[nom] = w
                else:
                    w = page_defilante(PageAVenir(lib, *A_VENIR[nom]))
                self.emplacement[nom] = self.pile.addWidget(w)
                self.section_de[nom] = i
        self._progres(0.75, "إعداد الأقسام…")
        # الرحاب: صفحة استقبال لكل قسم له أكثر من صفحة (2026-11-14). Alt+1…9 ثم Alt+0 تفتحها
        from PySide6.QtGui import QKeySequence, QShortcut
        self.rahbat, self.pile_rahba = {}, {}
        for i, (titre, fils) in enumerate(SECTIONS):
            touche = f"Alt+{(i + 1) % 10}" if i < 10 else ""
            if len(fils) > 1:
                self.rahbat[i] = PageRahba(self, i, titre, fils, touche)
                self.pile_rahba[i] = self.pile.addWidget(page_defilante(self.rahbat[i]))
            if touche:
                QShortcut(QKeySequence(touche), self, activated=lambda i=i: self.ouvrir_rahba(i))
        # معاينة الوثائق وتحريرها داخل النافذة (توجيه المدير 2026-11-15، نموذج «الورقة الشخصية»)
        self.page_doc = QWidget()
        self.page_doc.setObjectName("fond")
        self._v_doc = QVBoxLayout(self.page_doc)
        self._v_doc.setContentsMargins(0, 0, 0, 0)
        self.indice_doc = self.pile.addWidget(self.page_doc)
        self.avant_doc: int | None = None
        self.editeurs = []
        self.bandeau_page = BandeauPage(self, SECTIONS)
        self._boutons_suppression()
        self._habiller()
        self._habille = True
        self._disposition = h
        self._progres(0.85, "الشريط الجانبي…")
        self.barre = self._barre_laterale()
        h.addWidget(self.barre)
        from idara.ui.annees_ui import BandeauArchive
        droite = QWidget()
        dv = QVBoxLayout(droite)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(0)
        self.bandeau_archive = BandeauArchive(self)   # الاطلاع على سنة ماضية (طلب المدير 2026-11-12)
        dv.addWidget(self.bandeau_archive)
        dv.addWidget(self.bandeau_page)
        dv.addWidget(self.pile, 1)
        h.addWidget(droite, 1)
        self.setCentralWidget(centre)
        self._progres(0.93, "لوحة القيادة…")
        self.aller(0)

    def _habiller(self) -> None:
        """المحتوى الداخلي (طلب المدير 2026-11-17): رأس كل صفحة بلون قسمها وأيقونته، وأيقونة معبرة لكل زر
        (تُوضع آلياً عند ظهور الزر، في الصفحات والنوافذ المنبثقة)."""
        from idara.ui import pictos
        from idara.ui.composants import EnTete
        app = QApplication.instance()
        if app is not None and getattr(app, "_decorateur", None) is None:
            app._decorateur = pictos.Decorateur(app)
            app.installEventFilter(app._decorateur)
        for nom, attr in self.attr_page.items():
            page = self.__dict__.get(attr)
            if page is not None:
                self._habiller_page(nom, page)
        for b in self.findChildren(QPushButton):
            pictos.decorer(b)

    def _habiller_page(self, nom: str, page) -> None:
        from idara.ui import pictos
        from idara.ui.composants import EnTete
        section = next((titre for titre, fils in SECTIONS if any(n == nom for n, _ in fils)), None)
        for e in page.findChildren(EnTete):
            e.definir_section(section)
        for b in page.findChildren(QPushButton):
            if b.text().strip().startswith("حذف"):
                b.setObjectName("danger")
                b.setIcon(icones.corbeille())
                b.style().unpolish(b)
                b.style().polish(b)
            pictos.decorer(b)

    def __getattr__(self, nom: str):
        """بناء الصفحة عند أول طلب لها (self.page_x)، ثم وضعها في مكانها من الكومة."""
        fabriques = self.__dict__.get("_fabriques")
        if not fabriques or nom not in fabriques:
            raise AttributeError(nom)
        en_cours = self.__dict__.setdefault("_en_construction", set())
        if nom in en_cours:
            raise RuntimeError(f"بناء الصفحة {nom} يطلب نفسه")
        en_cours.add(nom)
        try:
            page = fabriques[nom]()
        finally:
            en_cours.discard(nom)
        setattr(self, nom, page)
        self._installer_page(nom, page)
        return page

    def _installer_page(self, attr: str, page) -> None:
        zones = self.__dict__.get("zones_pages")
        for nom, a in self.attr_page.items():
            if a != attr:
                continue
            from idara.ui import vidage_ui
            vidage_ui.installer_page(self, nom, page)
            if zones is not None and nom in zones:
                z = zones[nom]
                ancien = z.takeWidget()
                page.setObjectName("fond")
                page.setAttribute(Qt.WA_StyledBackground, True)
                z.setWidget(page)
                if ancien is not None:
                    ancien.deleteLater()
            if "_habille" in self.__dict__:
                self._habiller_page(nom, page)

    def page_construite(self, nom: str) -> bool:
        return self.attr_page.get(nom, "") in self.__dict__

    def construire_tout(self) -> None:
        """يبني كل الصفحات (للاختبارات واللقطات)."""
        for attr in set(self.attr_page.values()):
            getattr(self, attr)

    def _boutons_suppression(self) -> None:
        """أزرار الحذف بالأحمر مع علامة الحذف (اقتراح المدير 2026-11-03)."""
        for b in self.findChildren(QPushButton):
            if b.text().strip().startswith("حذف"):
                b.setObjectName("danger")
                b.setIcon(icones.corbeille())
                b.style().unpolish(b)
                b.style().polish(b)

    def _barre_laterale(self) -> QWidget:
        barre = BarreLaterale()
        barre.setObjectName("barreLaterale")
        barre.setFixedWidth(300)
        v = QVBoxLayout(barre)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(BandeZellige())
        tete = QHBoxLayout()
        tete.setContentsMargins(20, 20, 20, 16)
        tete.setSpacing(12)
        tete.addWidget(LogoMarque(44), 0, Qt.AlignTop)
        noms = QVBoxLayout()
        noms.setSpacing(0)
        a = QLabel(marque.NOM_COURT)   # «الشامل» بخط العناوين، وتحته «في الإدارة التربوية بالمغرب»
        a.setObjectName("navTitre")
        a.setToolTip(NOM_APPLICATION)
        s = QLabel(marque.SOUS_TITRE)
        s.setObjectName("navSous")
        self.nom_etab = QLabel()
        self.nom_etab.setObjectName("navSous")
        self.nom_etab.setWordWrap(True)
        self.l_conception = QLabel(marque.CONCEPTION)
        self.l_conception.setObjectName("navConception")
        noms.addWidget(a)
        noms.addWidget(s)
        noms.addWidget(self.l_conception)
        noms.addWidget(self.nom_etab)
        tete.addLayout(noms, 1)
        v.addLayout(tete)
        # السنة الدراسية المفتوحة: فتح سنة جديدة أو الاطلاع على السنوات الماضية (طلب المدير 2026-11-12)
        self.b_annee = QPushButton()
        self.b_annee.setObjectName("boutonAnnee")
        self.b_annee.setCursor(Qt.PointingHandCursor)
        self.b_annee.setToolTip("السنوات الدراسية: فتح سنة جديدة، أو الاطلاع على معطيات سنة ماضية")
        self.b_annee.clicked.connect(lambda: self.gerer_annees())
        ra = QHBoxLayout()
        ra.setContentsMargins(14, 0, 14, 10)
        ra.addWidget(self.b_annee)
        v.addLayout(ra)
        # البحث في الصفحات (اقتراح المدير 2026-11-06)
        self.recherche = QLineEdit()
        self.recherche.setObjectName("rechercheNav")
        self.recherche.setPlaceholderText("ابحث: صفحة، تلميذ، موظف… (Ctrl+K)")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self.filtrer_nav)
        self.recherche.returnPressed.connect(self.ouvrir_premier_resultat)
        rv = QHBoxLayout()
        rv.setContentsMargins(14, 0, 14, 10)
        rv.addWidget(self.recherche)
        v.addLayout(rv)
        # البحث الشامل (2026-11-13): التلاميذ والموظفون أيضاً، والنقر يفتح البطاقة. Ctrl+K يضع المؤشر في البحث
        from PySide6.QtGui import QKeySequence, QShortcut
        from PySide6.QtWidgets import QListWidget
        self.liste_personnes = QListWidget()
        self.liste_personnes.setObjectName("rechercheListe")
        self.liste_personnes.setMaximumHeight(190)
        self.liste_personnes.hide()
        self.liste_personnes.itemClicked.connect(self.ouvrir_personne)
        lp = QHBoxLayout()
        lp.setContentsMargins(14, 0, 14, 6)
        lp.addWidget(self.liste_personnes)
        v.addLayout(lp)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: (self.recherche.setFocus(), self.recherche.selectAll()))
        self.aucun_resultat = QLabel("لا صفحة بهذا الاسم.")
        self.aucun_resultat.setObjectName("navSous")
        self.aucun_resultat.setContentsMargins(20, 0, 20, 6)
        self.aucun_resultat.hide()
        v.addWidget(self.aucun_resultat)

        contenu = QWidget()
        contenu.setObjectName("navigation")
        nav = QVBoxLayout(contenu)
        nav.setContentsMargins(12, 8, 12, 8)
        nav.setSpacing(2)
        self.groupe = QButtonGroup(self)   # الصفحة المفتوحة: فرع أو قسم دون فروع
        self.groupe.setExclusive(True)
        self.boutons, self.sous, self.blocs, self.boutons_pages = [], [], [], {}
        for i, (nom, fils) in enumerate(SECTIONS):
            deroulant = len(fils) > 1
            prog = _programmes(fils, self.pages)
            b = BoutonNav(nom, nom if prog else f"{nom}  ·  قريباً", deroulant, len(fils))
            b.setCursor(Qt.PointingHandCursor)
            nav.addWidget(b)
            self.boutons.append(b)
            bloc = QWidget()
            bv = QVBoxLayout(bloc)
            bv.setContentsMargins(0, 0, 0, 4)
            bv.setSpacing(1)
            sous = []
            if deroulant:
                b.clicked.connect(lambda _=False, i=i: self.cliquer_section(i))
                for page, lib in fils:
                    sb = BoutonSous(lib if page in self.pages else f"{lib}  ·  قريباً")
                    sb.setCursor(Qt.PointingHandCursor)
                    sb.clicked.connect(lambda _=False, page=page: self.aller_a(page))
                    self.groupe.addButton(sb)
                    self.boutons_pages[page] = sb
                    bv.addWidget(sb)
                    sous.append(sb)
            else:
                b.clicked.connect(lambda _=False, page=fils[0][0]: self.aller_a(page))
                self.groupe.addButton(b)
                self.boutons_pages[fils[0][0]] = b
            bloc.setVisible(False)
            nav.addWidget(bloc)
            self.blocs.append(bloc)
            self.sous.append(sous)
        # إقفال البرنامج تحت الإعدادات (طلب المدير 2026-11-09): يُغلق بعد النسخة الاحتياطية المعتادة عند الإغلاق
        self.b_quitter = QPushButton("⏻  إقفال البرنامج")
        self.b_quitter.setObjectName("navQuitter")
        self.b_quitter.setCursor(Qt.PointingHandCursor)
        self.b_quitter.setToolTip("يُغلق البرنامج بعد حفظ نسخة احتياطية.")
        self.b_quitter.clicked.connect(self.close)
        nav.addSpacing(6)
        nav.addWidget(self.b_quitter)
        nav.addStretch()
        defil = QScrollArea()
        defil.setObjectName("defilNav")
        defil.setWidgetResizable(True)
        defil.setFrameShape(QFrame.NoFrame)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        defil.setWidget(contenu)
        v.addWidget(defil, 1)

        bas = FondZellige()
        bas.setMinimumHeight(130)
        bv = QVBoxLayout(bas)
        bv.setContentsMargins(24, 16, 24, 16)
        self.etat_sauvegarde = QLabel()
        self.etat_sauvegarde.setObjectName("navSous")
        bv.addWidget(self.etat_sauvegarde)
        b = QPushButton("نسخ إلى قرص خارجي")
        b.clicked.connect(self.exporter)
        bv.addWidget(b)
        self.l_droits = QLabel(f"{marque.DROITS}  ·  الإصدار ⁦{__version__}⁩")
        self.l_droits.setObjectName("navDroits")
        self.l_droits.setAlignment(Qt.AlignHCenter)
        self.l_droits.setWordWrap(True)
        bv.addWidget(self.l_droits)
        v.addWidget(bas)
        self.rafraichir_entete()
        return barre

    def rafraichir_entete(self) -> None:
        from idara.ui.annees_ui import libelle_bouton
        e = etab_srv.lire_etablissement(self.conn)
        self.nom_etab.setText(e.nom_ar if e else "")
        self.b_annee.setText(libelle_bouton(self.conn))
        n = len(sauvegarde.lister_sauvegardes(self.dossier))
        self.etat_sauvegarde.setText(f"النسخ الاحتياطية المحفوظة: {n}")

    def noms_pages(self) -> list[str]:
        return list(self.emplacement)

    def page_courante(self) -> str | None:
        i = self.pile.currentIndex()
        return next((nom for nom, k in self.emplacement.items() if k == i), None)

    def _rafraichir(self, nom: str) -> None:
        page = self.pages.get(nom)
        if page is not None and hasattr(page, "rafraichir"):
            page.rafraichir()

    def est_ouvert(self, i: int) -> bool:
        return not self.blocs[i].isHidden()

    def basculer(self, i: int, ouvert: bool | None = None) -> None:
        """يُظهر فروع القسم i أو يخفيها (الضغطة الثانية). فتح قسم يطوي الأقسام الأخرى."""
        ouvert = not self.est_ouvert(i) if ouvert is None else ouvert
        for k, bloc in enumerate(self.blocs):
            o = ouvert and k == i
            bloc.setVisible(o and bool(self.sous[k]))
            self.boutons[k].ouvrir(o)

    def ouvrir_document(self, chemin):
        """يعرض الوثيقة داخل النافذة: معاينة، ثم تعديل أو حفظ PDF أو صورة أو طبع، و«رجوع» إلى الصفحة السابقة.
        إن تعذر تحويلها تُفتح خارج البرنامج. إن كانت نافذة حوار مفتوحة، تُعرض في نافذة مستقلة فوقها."""
        from pathlib import Path

        from idara.services import bureautique
        from idara.ui.editeur import EditeurDocument
        modal = QApplication.activeModalWidget()
        try:
            e = EditeurDocument(Path(chemin), None, retour=self.fermer_document)
        except Exception:  # noqa: BLE001 — وثيقة لا يفهمها المحرر: لا نمنع المدير من فتحها
            bureautique.ouvrir_externe(chemin)
            return None
        # بلاغ المدير 2026-11-18: الوثيقة المولدة من نافذة منبثقة لا تظهر كاملة. النوافذ المنبثقة للبرنامج
        # (cederDocument) تُخفى مؤقتاً فتُعرض الوثيقة في الصفحة كاملة، و«رجوع» يعيد النافذة كما تُركت.
        if modal is not None and modal.property("cederDocument"):
            modal.hide()
            self._modale_suspendue = modal
            modal = None
        if modal is not None:
            from PySide6.QtWidgets import QDialog
            dlg = QDialog(modal)
            dlg.setWindowTitle(e.windowTitle())
            dlg.setLayoutDirection(Qt.RightToLeft)
            QVBoxLayout(dlg).addWidget(e)
            e.retour = lambda _e: dlg.close()
            ecran = dlg.screen().availableGeometry() if dlg.screen() else None
            dlg.resize(min(1100, ecran.width() - 40) if ecran else 1100, min(860, ecran.height() - 40) if ecran else 860)
            dlg.showMaximized() if ecran and ecran.height() < 900 else dlg.show()
            self.editeurs = [x for x in self.editeurs if x.isVisible()] + [e]
            return e
        if self.pile.currentIndex() != self.indice_doc:
            self.avant_doc = self.pile.currentIndex()
        for x in [x for x in self.editeurs if x.parent() is self.page_doc]:
            self._v_doc.removeWidget(x)
            x.close()
            x.deleteLater()
        self._v_doc.addWidget(e)
        self.editeurs = [x for x in self.editeurs if x.isVisible() and x.parent() is not self.page_doc] + [e]
        self.pile.setCurrentIndex(self.indice_doc)
        e.show()
        return e

    def fermer_document(self, e=None) -> None:
        """«رجوع»: يغلق المعاينة ويعيد الصفحة التي فُتحت منها."""
        for x in [x for x in self.editeurs if x.parent() is self.page_doc]:
            self._v_doc.removeWidget(x)
            x.close()
            x.deleteLater()
        self.editeurs = [x for x in self.editeurs if x.parent() is not self.page_doc and x.isVisible()]
        if self.pile.currentIndex() == self.indice_doc:
            self.pile.setCurrentIndex(self.avant_doc if self.avant_doc is not None else 0)
        m = getattr(self, "_modale_suspendue", None)
        self._modale_suspendue = None
        if m is not None:
            try:
                m.show()   # العودة إلى النافذة المنبثقة التي وُلّدت منها الوثيقة
                m.raise_()
            except RuntimeError:   # حُذفت النافذة في الأثناء
                pass

    def cliquer_section(self, i: int) -> None:
        """النقر على قسم: يفتح فروعه ويعرض رحبته؛ النقرة الثانية تطوي الفروع والصفحة تبقى."""
        if self.est_ouvert(i):
            self.basculer(i, False)
        else:
            self.ouvrir_rahba(i)

    def rahba_courante(self) -> int | None:
        k = self.pile.currentIndex()
        return next((i for i, n in self.pile_rahba.items() if n == k), None)

    def ouvrir_rahba(self, i: int) -> None:
        """يعرض رحبة القسم i (بطاقة لكل صفحة). القسم ذو الصفحة الواحدة يفتح صفحته مباشرة."""
        if i not in self.rahbat:
            self.aller(i)
            return
        self.basculer(i, True)
        coche = self.groupe.checkedButton()
        if coche is not None:   # لا صفحة مفتوحة: نرفع التحديد عن آخر فرع
            self.groupe.setExclusive(False)
            coche.setChecked(False)
            self.groupe.setExclusive(True)
        for k, b in enumerate(self.boutons):
            b.marquer(k == i)
        self.rahbat[i].rafraichir()
        self.pile.setCurrentIndex(self.pile_rahba[i])
        self.bandeau_page.afficher(i, None)

    def aller_a(self, nom: str) -> None:
        """يفتح صفحة باسمها، أو قسماً رئيسياً باسمه (أول فرع مبرمج فيه)."""
        if nom == "الصرف":   # صار تبويباً في صفحة جمعية دعم مدرسة النجاح (2026-11-20)
            self.aller_a("جمعية دعم مدرسة النجاح")
            self.page_asso.choisir_onglet(1)
            return
        if nom not in self.emplacement:
            titres = [t for t, _ in SECTIONS]
            if nom not in titres:
                raise KeyError(nom)
            self.aller(titres.index(nom))
            return
        i = self.section_de[nom]
        if not self.est_ouvert(i):   # يفتح فروع القسم (إن وُجدت) ويطوي الأقسام الأخرى
            self.basculer(i, True)
        self.boutons_pages[nom].setChecked(True)
        for k, b in enumerate(self.boutons):
            b.marquer(k == i)
        self.pages.get(nom)   # تُبنى قبل ظهورها
        self.pile.setCurrentIndex(self.emplacement[nom])
        self.bandeau_page.afficher(i, nom)
        self._rafraichir(nom)

    # ---------- البحث في الصفحات ----------
    def resultats_recherche(self, texte: str) -> list[str]:
        """الصفحات المطابقة لنص البحث (كل كلماته في اسم الصفحة أو قسمها أو كلماتها المفتاحية)."""
        mots = normaliser_recherche(texte).split()
        res = []
        for titre, fils in SECTIONS:
            for page, lib in fils:
                cible = normaliser_recherche(f"{lib} {titre} {page} {MOTS_CLES.get(page, '')}")
                if mots and all(m in cible for m in mots):
                    res.append(page)
        # الصفحة التي اسمها هو النص المكتوب أولاً (مثل «الامتحان» قبل «الامتحان المهني»)
        q = normaliser_recherche(texte).strip()
        libs = {pg: lb for _, fils in SECTIONS for pg, lb in fils}
        res.sort(key=lambda pg: 0 if q in (normaliser_recherche(pg).strip(), normaliser_recherche(libs[pg]).strip())
                 else 1)
        return res

    def resultats_personnes(self, texte: str, limite: int = 8) -> list[tuple[str, int, str]]:
        """تلاميذ وموظفون يطابقون النص (حرفان على الأقل): (النوع، المعرف، ما يُعرض)."""
        t = " ".join((texte or "").split())
        if len(t) < 2:
            return []
        res = []
        try:
            for r in el.rechercher(self.conn, t, limite=limite):
                res.append(("eleve", r["id"], f"تلميذ · {r['prenom_ar']} {r['nom_ar']} · {r['classe'] or ''}"))
        except Exception:  # noqa: BLE001
            pass
        mots = normaliser_recherche(t).split()
        for p in rh.lister(self.conn, actifs_seulement=False):
            cible = normaliser_recherche(f"{p.prenom_ar} {p.nom_ar} {p.ppr or ''} {p.nom_fr or ''} {p.prenom_fr or ''}")
            if all(m in cible for m in mots) or t.lower() in cible.lower():
                res.append(("personnel", p.id, f"موظف · {p.prenom_ar} {p.nom_ar}"))
        return res[:limite + 4]

    def _maj_personnes(self, texte: str) -> None:
        from PySide6.QtWidgets import QListWidgetItem
        ps = self.resultats_personnes(texte)
        self.liste_personnes.clear()
        for typ, ident, lib in ps:
            it = QListWidgetItem(lib)
            it.setData(Qt.UserRole, (typ, ident))
            self.liste_personnes.addItem(it)
        self.liste_personnes.setVisible(bool(ps))

    def ouvrir_personne(self, it) -> None:
        typ, ident = it.data(Qt.UserRole)
        self.recherche.clear()
        if typ == "eleve":
            self.aller_a("التلاميذ")
            self.page_eleves.ouvrir_fiche(ident)
        else:
            self.aller_a("الموارد البشرية")
            self.page_rh.ouvrir_vue(ident)

    def filtrer_nav(self, texte: str) -> list[str]:
        res = self.resultats_recherche(texte)
        self._maj_personnes(texte)
        if not texte.strip():
            for k, (_, fils) in enumerate(SECTIONS):
                self.boutons[k].show()
                for sb in self.sous[k]:
                    sb.show()
            courante = self.page_courante()
            self.basculer(self.section_de[courante] if courante else 0, True)
            self.aucun_resultat.hide()
            return []
        for k, (_, fils) in enumerate(SECTIONS):
            pages = [pg for pg, _ in fils]
            vis = [pg in res for pg in pages]
            self.boutons[k].setVisible(any(vis))
            for sb, v in zip(self.sous[k], vis):
                sb.setVisible(v)
            self.blocs[k].setVisible(any(vis) and bool(self.sous[k]))
            self.boutons[k].ouvrir(any(vis))
        self.aucun_resultat.setVisible(not res and self.liste_personnes.isHidden())
        return res

    def ouvrir_premier_resultat(self) -> None:
        res = self.resultats_recherche(self.recherche.text())
        if res:
            self.recherche.clear()
            self.aller_a(res[0])
        elif self.liste_personnes.count():
            self.ouvrir_personne(self.liste_personnes.item(0))

    # ---------- السنوات الدراسية ----------
    def gerer_annees(self):
        from idara.ui.annees_ui import DialogueAnnees
        d = DialogueAnnees(self)
        d.open()
        return d

    def changer_annee(self, libelle: str) -> None:
        annee_srv.consulter(self.conn, libelle)
        self.annee_changee()

    def annee_changee(self) -> None:
        """بعد تغيير السنة المفتوحة: الشريط، والتنبيه، وإعادة تحميل الصفحة الحالية."""
        self.rafraichir_entete()
        self.bandeau_archive.actualiser()
        courante = self.page_courante()
        if courante:
            self._rafraichir(courante)
        self.tableau.rafraichir()

    # ---------- المظهر ----------
    def appliquer_theme(self, nom: str) -> None:
        """يغيّر مظهر البرنامج فوراً ويحفظه في إعدادات الجهاز (اقتراح المدير 2026-11-06)."""
        # على النافذة الرئيسية فقط (نوافذها الفرعية ترثه): إعادة تنسيق التطبيق كله تمر على كل نافذة في الذاكرة
        feuille = theme.appliquer(nom)
        QApplication.instance().setFont(theme.charger_police())   # لكل مظهر خطه
        from idara.ui import pictos
        for b in self.findChildren(QPushButton):   # أيقونات الأزرار بألوان المظهر الجديد
            if b.property("picto"):
                b.setIcon(pictos.icone(b.property("picto"), "#FFFFFF" if b.objectName() == "principal" else theme.VERT))
        self.setStyleSheet(feuille)
        config_srv.ecrire_config(theme=theme.THEME_ACTUEL)
        self.bandeau_page.indice = None   # أزرار التنقل تُعاد بشكلها الجديد
        courante = self.page_courante()
        ancienne = self.barre
        self.barre = self._barre_laterale()
        self._disposition.replaceWidget(ancienne, self.barre)
        ancienne.deleteLater()
        if courante:
            self.aller_a(courante)
        self.tableau.rafraichir()

    def appliquer_style_boutons(self, style: str | None) -> None:
        """شكل أزرار التنقل أعلى الصفحات (مقترحات 2026-12-03)، فوراً، ويُحفظ."""
        theme.STYLE_BOUTONS = style
        config_srv.ecrire_config(style_boutons=style)
        self.bandeau_page.indice = None
        courante = self.page_courante()
        if courante:
            self.aller_a(courante)

    def aller(self, i: int) -> None:
        """يفتح القسم الرئيسي رقم i على أول فرع مبرمج فيه."""
        fils = SECTIONS[i][1]
        prog = _programmes(fils, self.pages)
        self.aller_a(prog[0] if prog else fils[0][0])

    def exporter(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "اختيار القرص الخارجي أو المجلد")
        if not d:
            return
        try:
            f = sauvegarde.exporter(self.dossier, __import__("pathlib").Path(d))
        except (sauvegarde.ErreurSauvegarde, OSError) as e:
            QMessageBox.warning(self, "تعذر النسخ", str(e))
            return
        QMessageBox.information(self, "تم النسخ", f"حُفظت النسخة في:\n{f}")

    def reinitialiser(self, mot: str | None = None) -> Path | None:
        """تصفير البرنامج بعد تأكيد مكتوب. mot (للاختبار) يعوّض نافذة التأكيد."""
        if mot is None:
            mot, ok = QInputDialog.getText(
                self, "تصفير البرنامج",
                "سيُحذف كل ما أُدخل في البرنامج، وتُحفظ قبل ذلك نسخة كاملة في مجلد النسخ الاحتياطية.\n"
                f"للتأكيد اكتب كلمة: {sauvegarde.MOT_CONFIRMATION}")
            if not ok:
                return None
        if mot.strip() != sauvegarde.MOT_CONFIRMATION:
            message(self.page_etab.message, "لم يُكتب التأكيد كما هو مطلوب؛ لم يُحذف شيء.", True)
            return None
        self.conn.close()
        try:
            securite = sauvegarde.reinitialiser(self.dossier)
        except Exception as e:  # noqa: BLE001
            self.conn = ouvrir_base(self.dossier.base)
            QMessageBox.critical(self, "تصفير البرنامج", f"تعذر التصفير، ولم يُحذف شيء: {e}")
            return None
        self.reinitialise = True
        self.reinitialisation.emit(securite)
        self.close()
        return securite

    def closeEvent(self, ev) -> None:
        if getattr(self, "reinitialise", False):   # القاعدة حُذفت: لا نسخ ولا اتصال
            super().closeEvent(ev)
            return
        try:
            sauvegarde.sauvegarde_quotidienne(self.dossier)
        except Exception:  # noqa: BLE001 — لا نمنع الإغلاق بسبب النسخ
            pass
        self.conn.close()
        super().closeEvent(ev)
