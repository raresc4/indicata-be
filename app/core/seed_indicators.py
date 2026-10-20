import asyncio
import uuid

from sqlmodel import select

from app.core.db import async_session
from app.core.exceptions import NotFoundError
from app.indicator.models import Indicator, IndicatorStatus
from app.project.models import Project

PROJECT_ID = uuid.UUID("171e24b9-9ddd-438c-bddb-9e8a04515751")

INDICATORS: list[tuple[str, str]] = [
    (
        "I.P.A.1.1.1",
        "Pentru desfășurarea domeniului de studii universitare de doctorat, IOSUD dispune de componente organizatorice și un sistem de management adecvate, a căror funcționare se bazează pe metodologii, regulamente și proceduri revizuite periodic, în condițiile legii.",
    ),
    (
        "I.P.A.1.2.1",
        "Opiniile membrilor facultății și departamentului, respectiv ale școlii doctorale și ale altor părți interesate sunt avute în vedere în procesul de adoptare și revizuire a metodologiilor, regulamentelor și procedurilor de aplicare.",
    ),
    (
        "I.P.A.2.1.1",
        "IÎS deține, în condițiile legii, spații dedicate proceselor de învățământ, de cercetare și administrative corespunzătoare, precum și pentru servicii destinate studenților, studenților doctoranzi și cursanților, prin care se asigură un mediu favorabil pentru viață și studiu, inclusiv pentru cei cu dizabilități. Sunt de asemenea asigurate spații optime pentru desfășurarea activităților personalului. Acestea sunt dotate în mod adecvat.",
    ),
    (
        "I.P.A.2.2.1",
        "Bunurile imobile și mobile sunt întreținute adecvat, astfel încât să fie asigurate condiții optime de studiu, cercetare și viață, precum și de muncă.",
    ),
    (
        "I.P.A.3.1.1",
        "Resursele umane ale componentei organizatorice sunt adecvate pentru desfășurarea activităților aferente domeniului de studii universitare de doctorat evaluat. Personalul didactic deține calificările și competențele profesionale necesare pentru a preda disciplinele care îi revin în statul de funcții.",
    ),
    (
        "I.P.A.3.1.2",
        "IÎS asigură dezvoltarea profesională și personală a personalului.",
    ),
    (
        "I.P.A.3.2.1",
        "Procedurile de recrutare sunt în concordanță cu prevederile legale, stabilite și derulate în mod transparent.",
    ),
    (
        "I.P.A.4.1.1",
        "Componenta organizatorică utilizează instrumente informatice în cadrul procedurilor proprii în vederea îmbunătățirii accesului și asigurării de servicii de calitate pentru membrii comunității proprii și beneficiarii indirecți ai educației.",
    ),
    (
        "I.P.B.1.1.1",
        "Programul de studii universitare de doctorat este dezvoltat și structurat în raport cu rezultatele așteptate ale învățării și este organizat în baza creditelor de studii transferabile. Acesta cuprinde totalitatea experiențelor de învățare, predare, instruire practică, cercetare și evaluare care împreună conduc la o calificare universitară.",
    ),
    (
        "I.P.B.1.2.1",
        "Programul de studii funcționează în condițiile actului de autorizare, respectiv de acreditare, vizând realizarea idealului educațional al învățământului superior conform legii.",
    ),
    (
        "I.P.B.2.1.1",
        "Rezultatele învățării sunt concordante cu nivelul calificării.",
    ),
    (
        "I.P.B.2.1.2",
        "Rezultatele așteptate ale învățării sunt corelate cu competențele solicitate de ocupațiile corespunzătoare, conform standardelor ocupaționale și/sau Clasificării europene a ocupațiilor (ESCO).",
    ),
    (
        "I.P.B.3.1.1",
        "Componenta organizatorică asigură implementarea principiilor învățării centrate pe student în cadrul curriculumului și prin strategiile didactice utilizate în activitățile și experiențele de învățare și predare.",
    ),
    (
        "I.P.B.3.1.2",
        "Componenta organizatorică asigură pentru studenți oportunități de a participa în programe de mobilități academice, desfășurate cu prezență fizică și/sau virtuală.",
    ),
    (
        "I.P.B.3.2.1",
        "Componenta organizatorică asigură oportunități echitabile pentru studenți, în concordanță cu potențialul și aspirațiile acestora, luând în considerare diversitatea stilurilor și abilităților de învățare.",
    ),
    (
        "I.P.B.4.1.1",
        "Componenta organizatorică asigură accesul pentru studenți, inclusiv pentru cei cu cerințe educaționale speciale/dizabilități, la resurse și servicii destinate susținerii procesului de învățare, adecvate în raport cu nevoile individuale de învățare, de domeniul de studii, ciclul de studii și forma de organizare a programului de studii.",
    ),
    (
        "I.P.B.5.1.1",
        "Rezultatele învățării sunt descrise în mod adecvat și sprijină înțelegerea așteptărilor studentului și cadrului didactic cu privire la conținutul disciplinelor din planul de învățământ.",
    ),
    (
        "I.P.B.5.1.2",
        "Verificarea obținerii rezultatelor învățării se realizează prin examene de evaluare pe parcurs și prin examene de finalizare a studiilor.",
    ),
    (
        "I.P.B.6.1.1",
        "Componenta organizatorică desfășoară activități sistematice pentru a asigura o tranziție facilă a absolvenților de la învățare la piața muncii.",
    ),
    (
        "I.P.B.7.1.1",
        "Componenta organizatorică aplică procedurile cu privire la admitere.",
    ),
    (
        "I.P.B.7.1.2",
        "Admiterea la programe de studii universitare se realizează cu respectarea principiilor echității și egalității de șanse, precum și cu instituirea unor măsuri de sprijin pentru asigurarea accesului grupurilor vulnerabile, aflate în situații de risc social și educațional, inclusiv a candidaților cu cerințe educaționale speciale și/sau dizabilități.",
    ),
    (
        "I.P.B.7.2.1",
        "Componenta organizatorică aplică reglementările privind activitatea profesională a studenților.",
    ),
    (
        "I.P.B.8.1.1",
        "Componenta organizatorică realizează acțiuni de cooperare internațională prin care sunt susținute mobilitatea membrilor comunității proprii și colaborarea în activitatea academică și de cercetare.",
    ),
    (
        "I.P.B.9.1.1",
        "Învățarea bazată pe investigație științifică și rezultatele cercetării sprijină și sunt valorificate în dobândirea rezultatelor învățării vizate prin programul de studii.",
    ),
    (
        "I.P.B.9.2.1",
        "Rezultatele cercetării științifice sunt vizibile la nivel național și internațional în domeniul științific respectiv și valorificate în mod adecvat.",
    ),
    (
        "I.P.C.1.1.1",
        "Componenta organizatorică realizează acțiuni și aplică proceduri, în mod consecvent, dovedind impactul acestora în îmbunătățirea calității educației la nivelul programului de studii.",
    ),
    (
        "I.P.C.1.2.1",
        "Opiniile membrilor comunității proprii și ale altor părți interesate sunt avute în vedere în procesul de implementare a procedurilor.",
    ),
    (
        "I.P.C.2.1.1",
        "În structura organizatorică a IÎS se constituie CEAC. Pot exista astfel de structuri și la nivelul componentei organizatorice.",
    ),
    (
        "I.P.C.2.2.1",
        "CEAC și structurile stabilite, după caz, la nivelul componentei organizatorice funcționează în baza regulamentului aprobat de către senatul universitar, în scopul realizării activităților de asigurare și evaluare internă, precum și de evaluare externă a calității educației.",
    ),
    (
        "I.P.C.2.2.2",
        "Comisia de etică universitară funcționează pe baza regulamentului aprobat de către senatul universitar și acționează independent față de orice altă structură sau persoană din cadrul instituției de învățământ superior, cu respectarea legii.",
    ),
    (
        "I.P.C.3.1.1",
        "Componenta organizatorică aplică în mod consecvent procedurile, dovedind impactul acestora în asigurarea calității.",
    ),
    (
        "I.P.C.3.1.2",
        "Membrii comunității proprii și alte părți interesate sunt implicate în procesul de punere în aplicare a procedurilor.",
    ),
    (
        "I.P.C.3.2.1",
        "Componenta organizatorică aplică proceduri de evaluare internă a calității pentru desfășurarea de noi programe de studii universitare de masterat universitare în domeniul de masterat evaluat.",
    ),
    (
        "I.P.C.4.1.1",
        "Componenta organizatorică analizează rezultatele procesului de evaluare semestrială de către studenți a prestației cadrelor didactice.",
    ),
    (
        "I.P.C.5.1.1",
        "Componenta organizatorică colectează și analizează în mod sistematic date necesare procesului de asigurare internă a calității.",
    ),
    (
        "I.P.C.6.1.1",
        "Componenta organizatorică asigură publicarea și accesul la informațiile de interes public cu privire la programul de studii evaluat.",
    ),
    (
        "I.P.C.6.1.2",
        "Componenta organizatorică asigură transparența proceselor decizionale.",
    ),
    (
        "I.P.C.7.1.1",
        "Componenta organizatorică colectează și transmite datele solicitate, respectiv elaborează și publică rapoarte, asigurând respectarea obligațiilor care decurg din răspunderea publică.",
    ),
    (
        "I.P.C.8.1.1",
        "Componenta organizatorică desfășoară procedurile aferente procesului de evaluare externă a calității, în vederea organizării, în condițiile legii, a programului de studii evaluat.",
    ),
]


async def seed() -> None:
    async with async_session() as session:
        project = await session.get(Project, PROJECT_ID)
        if project is None:
            raise NotFoundError("Project not found")

        existing = await session.exec(
            select(Indicator.code).where(Indicator.project_id == PROJECT_ID)
        )
        existing_codes = set(existing.all())

        created = 0
        for position, (code, title) in enumerate(INDICATORS, start=1):
            if code in existing_codes:
                continue
            session.add(
                Indicator(
                    project_id=PROJECT_ID,
                    code=code,
                    title=title,
                    position=position,
                    status=IndicatorStatus.empty,
                )
            )
            created += 1

        await session.commit()

        result = await session.exec(
            select(Indicator)
            .where(Indicator.project_id == PROJECT_ID)
            .order_by(Indicator.position)
        )
        rows = result.all()

        print(f"Project {PROJECT_ID}: {project.name}")
        print(f"Inserted {created} indicator(s); total now {len(rows)}.")
        for indicator in rows:
            print(f"  {indicator.position:>2}. {indicator.code} [{indicator.status.value}] {indicator.title[:60]}")


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
