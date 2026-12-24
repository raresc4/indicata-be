import asyncio

from sqlalchemy.dialects.postgresql import insert
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.db import async_session
from app.project.models import University

UNIVERSITIES = [
    University(
        id="upt",
        name="Universitatea Politehnica Timișoara",
        city="Timișoara",
        county="Timiș",
        acronym="UPT",
        url="https://www.upt.ro",
    ),
    University(
        id="uvt",
        name="Universitatea de Vest din Timișoara",
        city="Timișoara",
        county="Timiș",
        acronym="UVT",
        url="https://www.uvt.ro",
    ),
    University(
        id="ubb",
        name="Universitatea Babeș-Bolyai",
        city="Cluj-Napoca",
        county="Cluj",
        acronym="UBB",
        url="https://www.ubbcluj.ro",
    ),
    University(
        id="ub",
        name="Universitatea din București",
        city="București",
        county="București",
        acronym="UB",
        url="https://unibuc.ro",
    ),
    University(
        id="utcn",
        name="Universitatea Tehnică din Cluj-Napoca",
        city="Cluj-Napoca",
        county="Cluj",
        acronym="UTCN",
        url="https://www.utcluj.ro",
    ),
    University(
        id="uaic",
        name="Universitatea Alexandru Ioan Cuza din Iași",
        city="Iași",
        county="Iași",
        acronym="UAIC",
        url="https://www.uaic.ro",
    ),
    University(
        id="tuiasi",
        name="Universitatea Tehnică Gheorghe Asachi din Iași",
        city="Iași",
        county="Iași",
        acronym="TUIASI",
        url="https://www.tuiasi.ro",
    ),
    University(
        id="ase",
        name="Academia de Studii Economice din București",
        city="București",
        county="București",
        acronym="ASE",
        url="https://www.ase.ro",
    ),
]


async def seed_universities(session: AsyncSession) -> None:
    rows = [entry.model_dump() for entry in UNIVERSITIES]
    statement = insert(University).values(rows)
    updatable = {
        column: statement.excluded[column] for column in rows[0] if column != "id"
    }
    await session.exec(statement.on_conflict_do_update(index_elements=["id"], set_=updatable))
    await session.commit()


async def seed() -> None:
    async with async_session() as session:
        await seed_universities(session)
    print(f"Upserted {len(UNIVERSITIES)} universities.")


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
