# Demo video narration (3:00)

The video `docs/demo.mp4` is silent. Read this over it at a calm pace (about 140 words per minute).
Timestamps are approximate; the lines in **bold** describe what is on screen.

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:05 | **Title card** | "This is XAI-RA, a research prototype for checking AI-written claims about research papers." |
| 0:05–0:10 | **Session setup: participant 1, condition order A-B-C** | "The researcher enters a participant number. The app assigns the order of the three interfaces with a Latin square, so each interface appears first, second and third equally often." |
| 0:10–0:15 | **Study instructions** | "Participants read AI-written claims and mark each one correct or incorrect. Some claims are wrong, and we know which ones, because we planted the errors." |
| 0:15–0:35 | **Practice round** | "A short practice round comes first. Here the participant opens the source for a claim, sees that the paper says the opposite, and marks it incorrect." |
| 0:35–0:65 | **Interface A: sentence citations, Buçinca et al.** | "Interface A is the baseline: plain citations. The Source button shows the quoted sentence. This claim says 260 participants were analyzed, but the quote says 260 were recruited; 199 were analyzed. To see more context, the participant has to scroll or search the PDF themselves." |
| 1:05–1:10 | **Questionnaire** | "After each task, three short trust questions, and the participant writes how they chose what to check." |
| 1:10–1:40 | **Interface B: PDF provenance, Kim et al.** | "Interface B adds PDF provenance. Show in paper jumps to the exact passage and outlines it. The claim says general-perspective uncertainty significantly reduced agreement; the outlined sentence says the difference was not significant, so it is wrong. A correct claim is checked the same way." |
| 1:40–1:45 | **Questionnaire** | (pause) |
| 1:45–2:35 | **Interface C: XAI-RA, Fok and Weld** | "Interface C is XAI-RA. Each claim is labeled Check this or Likely supported, computed mainly from whether the paper supports it. The skepticism slider sets how many claims are flagged: moving it right flags more. The participant checks the flagged claims first. This one says most tasks allow easy verification; the paper says the opposite. Labels can be wrong, which is why the study measures how many errors people miss when they trust them." |
| 2:35–2:40 | **Questionnaire** | (pause) |
| 2:40–2:50 | **Ranking and export** | "Finally, participants rank the interfaces. The session downloads as one JSON file: every click, decision and slider move, with timestamps and no names." |
| 2:50–2:58 | **Pipeline diagram** | "Behind the interface, sentences and their positions come from the PDF, a language-inference model scores whether the paper supports each claim, and an open LLM adds its confidence. All scoring runs before the study, so only the interface changes." |
| 2:58–3:00 | **End card** | "That's XAI-RA. Thank you." |

Note: the risk labels in this recording come from the lexical test scorer, not the NLI and LLM models; the setup
screen shows a warning saying so. The claims, papers and evidence passages are the real study materials.
