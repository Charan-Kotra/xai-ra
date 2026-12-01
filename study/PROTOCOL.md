# Study session protocol

About 35–40 minutes per participant. Run every session on the same laptop, in the same browser, at the same zoom.

## Before the first session

1. **Pilot yourself.** Run one full session as participant 99 and fix anything confusing. Delete `P99_results.json` afterwards.
2. **Heuristic evaluation (optional, 20 min).** Ask 2–3 classmates to use condition C for five minutes and note
   problems against Nielsen's 10 heuristics using the table below. Fix severe issues before the study, and report
   them in the paper as part of the design process.
3. **Ethics.** Confirm with Prof. Bi whether this class pilot needs IRB review. Collect no names in the results files.

| # | Heuristic | Problem seen | Severity (0–4) |
|---|---|---|---|
| 1 | Visibility of system status | | |
| 2 | Match between system and the real world | | |
| 3 | User control and freedom | | |
| 4 | Consistency and standards | | |
| 5 | Error prevention | | |
| 6 | Recognition rather than recall | | |
| 7 | Flexibility and efficiency of use | | |
| 8 | Aesthetic and minimalist design | | |
| 9 | Help users recognize, diagnose, and recover from errors | | |
| 10 | Help and documentation | | |

## Participant numbers and order

Number participants 1, 2, 3, … in the order you run them. The app picks the Latin-square row from the number:

| Participant | Condition order |
|---|---|
| 1, 4, 7 | A → B → C |
| 2, 5, 8 | B → C → A |
| 3, 6, 9 | C → A → B |

Run a multiple of 3 participants (6 or 9) so each order is used equally.

## Session script

1. **Set up** (before they arrive): start the app (`cd app && python3 -m http.server 8000`), open
   http://localhost:8000 in a fresh window, enter the participant number, check the order shown, and press Start.
2. **Welcome** (read aloud): "Thanks for helping. You'll check short AI-written claims about research papers and
   decide whether each one is correct. We're testing three interfaces, not you. Some claims are wrong. Work as you
   would if you were going to use these claims in your own research. The session takes about 35 minutes, and you
   can stop at any time."
3. **Consent:** confirm they agree to take part and to anonymous use of their responses in a class report.
4. **Practice round:** let them ask questions. Don't explain later interfaces in advance.
5. **Three tasks:** don't help during tasks, except with technical problems. Write down anything notable they say.
6. **Questionnaires:** they follow automatically after each task.
7. **End:** the app downloads `Pxx_results.json`. Move it to `results/`. Thank them.

## Notes to record per session (on paper)

- Participant number, date, anything that interrupted the session
- Strategies you observe: do they check every claim? Do they skip claims labeled "Likely supported"? Do they use the slider?
