import json

with open("data/tracks.json") as f:
    TRACKS = json.load(f)
with open("data/students.json") as f:
    STUDENTS = json.load(f)

assert len(TRACKS) == 3 and len(STUDENTS) >= 10
for s in STUDENTS:
    print(s["id"], s["name"], "-", s["case"])