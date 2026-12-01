"""Words for internships, working-student roles, theses and traineeships in the European languages the crawler meets, and what to type
into a job board to find them in each country. One place, so the job type, the student pages and the board searches agree."""

import re

# a posting for someone still studying (or doing the work placement that finishes a study)
INTERNSHIP = (
    # English
    r"intern|interns|internship|internships|working student|summer student|student (assistant|job|worker)|co-?op|apprentice\w*",
    r"thesis|(master'?s?|bachelor'?s?) thesis|graduation (project|internship|assignment|thesis)|summer (internship|school)|industrial placement",
    # Dutch
    r"stage|stages|stagiair\w*|stageplek|stageplaats|stage ?plek|meewerkstage|afstudeer\w*|studentassistent|bijbaan|studentenbaan|praktijkopdracht",
    # German
    r"praktik(um|a|ant\w*|umsplatz)|\w+praktik(um|a|ant\w*)|praxissemester|werkstudent\w*|werkstudierende\w*|abschlussarbeit|(bachelor|master)arbeit",
    r"studentische\w* (hilfskraft|aushilfe|mitarbeit\w*)|duales studium|dual\w* student\w*",
    # French (also Belgium, Luxembourg, Switzerland)
    r"stagiaires?|alternance|alternant\w*|apprentissage",
    # Italian
    r"stagist\w|tirocini\w*|tirocinante|tesista|tesi di laurea",
    # Spanish, Portuguese, Polish, Czech, Nordic, Finnish, Hungarian
    r"pr[aá]cticas|becari[oa]s?|est[aá]gio|estagi[aá]ri[oa]|sta[żz]|sta[żz]yst\w*|praktykant\w*|st[aá][žz]|praktik|praktikplads|praktikant\w*|harjoittelija|gyakornok\w*",
)
TRAINEE = (
    r"trainee|traineeships?|trainee ?program\w*|\w*trainee|graduate (programme|program|scheme|trainee|job|software engineer|developer)",
    r"management trainee|young (professional|talent)s?|starters? ?programma|starterfunctie|leerwerk|early[- ]careers?",
    r"ausbildung|apprendistato|apprendista|neo ?-?laureat\w*|neodiplomat\w*|jeunes? dipl[oô]m[eé]\w*|reci[eé]n graduad\w*",
)

INTERN_RE = re.compile(r"\b(" + "|".join(INTERNSHIP) + r")\b", re.I)
TRAINEE_RE = re.compile(r"\b(" + "|".join(TRAINEE) + r")\b", re.I)
# in a link ("/jobs/praktikum-software", "/lavora-con-noi/stage_it"), where words are glued with - and _
SLUG_RE = re.compile(r"(?<![a-z])(" + "|".join(INTERNSHIP + TRAINEE) + r"|student|graduate)(?![a-z])", re.I)
# a link worth following to look for student postings (looser: parts of words)
PAGE_RE = re.compile(
    r"intern(?!ation)|stage|stagiair|student|graduate|trainee|early[- ]career|werkstudent|afstudeer|thesis|campus|young[- ]talent|starters?"
    r"|praktik|praktyk|studierende|abschlussarbeit|ausbildung|tirocin|neolaureat|alternance|apprenti|pr[aá]cticas|becari|est[aá]gio|jeunes[- ]dipl",
    re.I,
)

# what to type into a job board, best first. Software roles: that is what these phrases name.
_GERMAN = ("Praktikum Softwareentwicklung", "Werkstudent Informatik", "software internship")
_ENGLISH = ("software internship", "graduate software engineer")
BOARD_TERMS = {
    "DE": _GERMAN,
    "AT": _GERMAN,
    "CH": ("Praktikum Informatik", "stage informatique", "software internship"),
    "NL": ("stage software", "afstudeerstage ICT", "software internship"),
    "BE": ("stage informatica", "stage développeur", "software internship"),
    "LU": ("stage développeur", "software internship"),
    "FR": ("stage développeur", "alternance développeur", "software internship"),
    "IT": ("stage sviluppatore", "tirocinio informatica", "software internship"),
    "ES": ("prácticas desarrollador", "becario informática", "software internship"),
    "PT": ("estágio programador", "software internship"),
    "PL": ("staż programista", "software internship"),
}


def board_terms(country: str) -> tuple[str, ...]:
    return BOARD_TERMS.get(country, _ENGLISH)
