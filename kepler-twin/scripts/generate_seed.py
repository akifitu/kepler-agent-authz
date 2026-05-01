"""Parse İTÜ course list TSV dumps into the app/data/seed.yaml format.

Run from the kepler-twin/ directory:
    .venv/bin/python scripts/generate_seed.py
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KEPLER_TWIN = Path(__file__).resolve().parents[1]
SEED_YAML = KEPLER_TWIN / "app" / "data" / "seed.yaml"

INPUT_FILES = [
    PROJECT_ROOT / "Yapıştırılan metin.txt",
    PROJECT_ROOT / "Yapıştırılan metin (2).txt",
    PROJECT_ROOT / "Yapıştırılan metin (3).txt",
    PROJECT_ROOT / "Yapıştırılan metin (4).txt",
]

SEMESTER = "2025-2026 Bahar"
CRN_RE = re.compile(r"^\d{5}\t")
CODE_RE = re.compile(r"^([A-ZÇĞİÖŞÜ]+)\s*(\S+)$")


def merge_multiline_records(lines: list[str]) -> list[str]:
    records: list[list[str]] = []
    buf: list[str] = []
    for line in lines:
        if CRN_RE.match(line):
            if buf:
                records.append(buf)
            buf = [line]
        elif line.strip() and buf:
            buf.append(line)
    if buf:
        records.append(buf)
    return ["\t".join(chunk) for chunk in records]


def pick_first(value: str) -> str:
    """From 'Cuma\\tCuma' or 'Çarşamba\\nPerşembe' style, pick the first non-empty token."""
    parts = [p.strip() for p in re.split(r"[\t\s]+", value) if p.strip()]
    return parts[0] if parts else ""


def parse_time(raw: str) -> tuple[str, str] | None:
    raw = raw.strip()
    if not raw or raw in ("-", "-/-"):
        return None
    first = raw.split()[0] if " " in raw else raw
    first = first.split("\t")[0]
    if "/" not in first:
        return None
    start, end = first.split("/", 1)
    if ":" not in start or ":" not in end:
        return None
    return start.strip(), end.strip()


def infer_credits(title: str, code: str) -> int:
    low = title.lower()
    if any(k in low for k in ("lab.", "laboratory", "laboratuvar")):
        return 1
    if any(k in low for k in ("bitirme", "graduation", "tasarım", "design", "proje", "project")):
        return 4
    digits = re.search(r"\d+", code)
    if digits:
        n = int(digits.group())
        if n // 100 in (1, 2):
            return 4
        return 3
    return 3


def department_from_code(code: str) -> str:
    m = CODE_RE.match(code)
    return m.group(1) if m else code.split()[0] if code else "GEN"


def parse_record(record: str) -> dict | None:
    fields = [f.strip() for f in record.split("\t")]
    if len(fields) < 11:
        return None
    crn = fields[0]
    full_code = fields[1]
    title = fields[2]
    method = fields[3]
    instructor = fields[4]
    building = fields[5]
    day = fields[6]
    time = fields[7]
    room = fields[8]
    try:
        capacity = int(fields[9] or "0")
    except ValueError:
        capacity = 0
    try:
        enrolled = int(fields[10] or "0")
    except ValueError:
        enrolled = 0

    if method == "Ek Sınav":
        return None

    time_parsed = parse_time(time)
    if time_parsed is None:
        return None
    day_clean = pick_first(day)
    if not day_clean or day_clean == "-":
        return None

    code_match = CODE_RE.match(full_code)
    if not code_match:
        return None
    course_code = code_match.group(1)
    course_number = code_match.group(2)

    room_clean = pick_first(room) if room not in ("-", "--") else "—"
    building_clean = pick_first(building) if building not in ("-", "--") else "EEB"
    instructor_clean = instructor.replace(",\n", ", ").replace("\n", " ").strip() or "—"

    capacity = capacity if capacity > 0 else 40

    return {
        "crn": crn,
        "course_code": course_code,
        "course_number": course_number,
        "title": title,
        "instructor": instructor_clean,
        "credits": infer_credits(title, full_code),
        "capacity": capacity,
        "department": course_code,
        "semester": SEMESTER,
        "day": day_clean,
        "time_start": time_parsed[0],
        "time_end": time_parsed[1],
        "building": building_clean,
        "room": room_clean,
    }


def parse_file(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()[1:]
    merged = merge_multiline_records(lines)
    out: list[dict] = []
    for rec in merged:
        parsed = parse_record(rec)
        if parsed:
            out.append(parsed)
    return out


def main() -> None:
    all_courses: dict[str, dict] = {}
    for path in INPUT_FILES:
        if not path.exists():
            print(f"SKIP (missing): {path.name}")
            continue
        courses = parse_file(path)
        for c in courses:
            all_courses[c["crn"]] = c
        print(f"  {path.name}: {len(courses)} courses")
    course_list = sorted(all_courses.values(), key=lambda c: (c["course_code"], c["course_number"], c["crn"]))
    print(f"\nTotal unique courses: {len(course_list)}")

    students = [
        {
            "student_number": "090220101",
            "first_name": "Demo",
            "last_name": "Alice",
            "email": "alice@example.edu",
            "department": "Elektronik ve Haberleşme Mühendisliği",
            "faculty": "Elektrik-Elektronik Fakültesi",
            "gpa": 3.12,
            "total_credits": 0,
            "max_credits": 30,
            "password": "local-alice-password",
        },
        {
            "student_number": "090220102",
            "first_name": "Demo",
            "last_name": "Bob",
            "email": "bob@example.edu",
            "department": "Elektrik Mühendisliği",
            "faculty": "Elektrik-Elektronik Fakültesi",
            "gpa": 3.45,
            "total_credits": 0,
            "max_credits": 30,
            "password": "local-bob-password",
        },
    ]

    alice_prefs = ["23614", "21993", "22020", "22026", "22038", "22039"]
    bob_prefs = ["21718", "21709", "21759", "21802", "21805"]

    available = {c["crn"] for c in course_list}
    alice_picks = [c for c in alice_prefs if c in available][:6]
    bob_picks = [c for c in bob_prefs if c in available][:5]

    enrollments: list[dict] = []
    alice_total = 0
    bob_total = 0
    by_crn = {c["crn"]: c for c in course_list}

    for crn in alice_picks:
        enrollments.append({"student_number": "090220101", "crn": crn})
        alice_total += by_crn[crn]["credits"]
    for crn in bob_picks:
        enrollments.append({"student_number": "090220102", "crn": crn})
        bob_total += by_crn[crn]["credits"]

    students[0]["total_credits"] = alice_total
    students[1]["total_credits"] = bob_total

    data = {
        "registration_period": {
            "semester": SEMESTER,
            "starts_at": "2026-02-01T00:00:00",
            "ends_at": "2026-09-30T23:59:59",
            "is_active": True,
        },
        "students": students,
        "courses": course_list,
        "enrollments": enrollments,
    }

    SEED_YAML.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200),
        encoding="utf-8",
    )
    print(f"\n✓ wrote {SEED_YAML}")
    print(f"  {len(students)} students, {len(course_list)} courses, {len(enrollments)} enrollments")
    print(f"  Alice — {len(alice_picks)} courses / {alice_total} credits")
    print(f"  Bob — {len(bob_picks)} courses / {bob_total} credits")


if __name__ == "__main__":
    main()
