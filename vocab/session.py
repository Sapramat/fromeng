import random
from dataclasses import dataclass

from vocab import model, settings


@dataclass
class Session:
    words: list[str]
    plan: list[str]
    ranks: list[int]
    known: list[bool]
    pseudo_known: list[bool]
    position: int
    word: str
    rank: int


def make_plan(pseudowords: list[str], n_real: int, n_pseudo: int) -> list[str]:
    total = n_real + n_pseudo
    places = random.sample(range(settings.FIRST_PSEUDO_QUESTION - 1, total), n_pseudo)
    chosen = random.sample(pseudowords, n_pseudo)
    plan = [""] * total
    for place, pseudo in zip(places, chosen):
        plan[place] = pseudo
    return plan


def new_session(words: list[str], pseudowords: list[str], quick: bool) -> Session:
    if quick:
        plan = make_plan(pseudowords, settings.QUICK_REAL, settings.QUICK_PSEUDO)
    else:
        plan = make_plan(pseudowords, settings.FULL_REAL, settings.FULL_PSEUDO)
    session = Session(words, plan, [], [], [], 0, "", 0)
    prepare_question(session)
    return session


def next_rank(session: Session) -> int:
    asked = len(session.ranks)
    if asked < len(settings.LADDER):
        return random.choice(model.nearest_unused(settings.LADDER[asked], set(session.ranks)))
    return model.choose_rank(session.ranks, session.known)


def prepare_question(session: Session) -> None:
    pseudo = session.plan[session.position]
    if pseudo != "":
        session.word = pseudo
        session.rank = 0
    else:
        session.rank = next_rank(session)
        session.word = session.words[session.rank - 1]


def answer(session: Session, number: int, is_known: bool) -> bool:
    if number != session.position or is_finished(session):
        return False
    if session.rank == 0:
        session.pseudo_known.append(is_known)
    else:
        session.ranks.append(session.rank)
        session.known.append(is_known)
    session.position += 1
    if not is_finished(session):
        prepare_question(session)
    return True


def is_finished(session: Session) -> bool:
    return session.position >= len(session.plan)


def can_show_result(session: Session) -> bool:
    return len(session.ranks) >= settings.MIN_REAL_FOR_RESULT
