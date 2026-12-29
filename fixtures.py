"""A fictional planetarium schedule and a separately written answer key."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    id: str
    text: str


@dataclass(frozen=True)
class Question:
    prompt: str
    source_id: str
    room: str
    time: str


SCHEDULE = (
    Document("s01", "Amber Comet plays in A1 at 09:15."),
    Document("s02", "Amber Moon plays in B2 at 10:30."),
    Document("s03", "Silver Moon plays in C3 at 11:45."),
    Document("s04", "Silver Orbit plays in D4 at 12:00."),
    Document("s05", "Violet Orbit plays in E5 at 13:15."),
    Document("s06", "Violet Nova plays in F6 at 14:30."),
    Document("s07", "Golden Nova plays in G7 at 15:45."),
    Document("s08", "Golden Eclipse plays in H8 at 16:00."),
    Document("s09", "Blue Eclipse plays in J9 at 17:15."),
    Document("s10", "Blue Comet plays in K10 at 18:30."),
)

QUESTIONS = (
    Question("Where and when is Amber Comet?", "s01", "A1", "09:15"),
    Question("When and where can I see Amber Moon?", "s02", "B2", "10:30"),
    Question("Which room and time for Silver Moon?", "s03", "C3", "11:45"),
    Question("Where and when does Silver Orbit start?", "s04", "D4", "12:00"),
    Question("What room and time for Violet Orbit?", "s05", "E5", "13:15"),
    Question("When and where is Violet Nova?", "s06", "F6", "14:30"),
    Question("Where and when can I watch Golden Nova?", "s07", "G7", "15:45"),
    Question("Which room and time for Golden Eclipse?", "s08", "H8", "16:00"),
    Question("When and where does Blue Eclipse start?", "s09", "J9", "17:15"),
    Question("Where and when is Blue Comet?", "s10", "K10", "18:30"),
)
