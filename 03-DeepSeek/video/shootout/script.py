# Narration for the model shoot-out explainer (03-DeepSeek/lab/shootout). One list entry per caption.
SCENES = [
 ("title", [
  "Model shoot-out on the DGX Spark: Qwen3.6 against Qwen4.",
  "Both are 35-billion-parameter mixture-of-experts models, both in NVFP4, both on vLLM. One question: should Qwen4 replace Qwen3.6 as the model behind fast and smart?",
 ]),
 ("why", [
  "Why not just read the model card? Because published scores come from other machines, other settings, and other kinds of questions.",
  "A spec sheet tells you a car's top speed. A test drive on your own roads tells you whether you want to drive it every day.",
  "So the shoot-out tests both: public benchmarks that anyone can compare, and prompts from your own work that only you care about.",
  "And before any number came in, we wrote down a decision rule. That way the result can't be bent to fit a favourite.",
 ]),
 ("fair", [
  "Step one is making the race fair. Every test tool sends its own settings, and every model has its own defaults.",
  "So no test talked to vLLM directly. A small program, the settings proxy, sat in between on port 18100.",
  "It forced the same sampling on every request: temperature 0.6, top-p 0.95, top-k 20, and up to 16,384 tokens, with thinking on for everything except the vision and load tests.",
  "It also dropped the benchmarks' stop strings, which would have cut the thinking short, and it logged every request, with its time and token counts.",
  "Think of it as a referee who checks that both runners wear the same shoes and start from the same line.",
 ]),
 ("suites", [
  "Then eight kinds of test, all run by one script on the Spark.",
  "Five public benchmarks: GPQA Diamond for hard science, MMLU-Pro for broad knowledge, GSM8K-Platinum for math, IFEval for following exact instructions, and HumanEval+ for code.",
  "Then the lab's own suites: 40 tool-calling cases, 14 images to read, a needle hidden in a long document, and a load test from one to sixteen users.",
  "And last, a blind A/B test on 30 prompts from your own work.",
 ]),
 ("bench", [
  "The public benchmarks ran on two standard tools: lm-eval from EleutherAI, and EvalPlus.",
  "lm-eval acts like a chat client. It sends each question to the proxy as a chat message, takes the answer, and scores it with the benchmark's own rules.",
  "EvalPlus asks for Python functions, then actually runs them against hidden test cases.",
  "Every score gets a 95 percent interval. Like a poll, a few hundred questions give a range, not an exact number. Two scores whose ranges overlap could be the same.",
 ]),
 ("abhow", [
  "The blind A/B works like a taste test with unmarked cups.",
  "Both models answered the same 30 prompts: voice gateways, contact center, data-center fabrics, AI networking, and the lab itself.",
  "For each prompt, a coin flip decided which answer was shown as one and which as two. The key went into a separate file.",
  "The judge picked the better answer without the key: correct first, then usable, then clear. An empty answer lost.",
  "Then the reveal matched the picks to the key, and a sign test checked whether the result could be luck.",
 ]),
 ("run", [
  "On the Spark it looked like this. A port-forward makes vLLM reachable, then one command runs the whole suite for one model.",
  "The proxy prints its settings, then each test runs in turn. Inside tmux, so it survives a dropped SSH session.",
  "GPQA needs a Hugging Face login, so it ran separately at the end, for both models, and the script put the lab back afterwards.",
  "Finally one command reads both result folders and writes the report with the decision.",
 ]),
 ("acc", [
  "Here are the accuracy results. Blue is Qwen3.6, orange is Qwen4.",
  "Qwen3.6 is ahead on all five benchmarks, by 0.7 to 4.4 points.",
  "Most gaps sit inside the overlapping ranges, so each one alone could be chance. Only IFEval, at minus 4.4 points, is a real difference.",
  "Tool calling and vision point the same way: one miss each for Qwen4. Seven results, all in the same direction. That pattern is hard to explain by luck.",
 ]),
 ("speed", [
  "Speed tells the opposite story.",
  "Qwen4 answers three to five times faster. The median answer took 12 seconds instead of 48.",
  "The reason is thinking. On the math benchmark, Qwen3.6 spent 89 percent of its output reasoning. Qwen4 spent 35 percent.",
  "Less thinking is faster, and it is the most likely reason Qwen4 lost a few points of accuracy.",
  "Under load, Qwen3.6 reached 379 tokens per second at sixteen users. Qwen4 stalled at 219, but only because its test server allowed eight requests at a time.",
 ]),
 ("abres", [
  "On your own prompts, the blind A/B went to Qwen4, 27 to 3. The sign test says that is not luck.",
  "Many losing answers made up CLI commands, and two answers were empty: the model spent its whole token budget thinking and never wrote a reply.",
  "But remember who judged: an AI model, on 30 prompts. Qwen4's answers were longer and more polished, and judges tend to reward that.",
 ]),
 ("rule", [
  "Now the decision rule, written before the test. Qwen4 had to pass four checks.",
  "Win the A/B at least as often as it loses: pass. Tool calling not clearly worse: pass. Lower median answer time: pass.",
  "Stay within 2 points on every public benchmark: fail, on GPQA, IFEval, and HumanEval+.",
  "One failed check means keep the current model. Verdict: keep Qwen3.6.",
 ]),
 ("real", [
  "Then came the real test. Tempted by the speed and the A/B win, we switched the lab to Qwen4 anyway.",
  "In real use it gave false answers, stated with confidence. Within an hour it was rolled back with one git revert.",
  "Thirty judged prompts missed what an hour of real questions found. The benchmarks, which measure accuracy, had it right.",
 ]),
 ("end", [
  "Three lessons to keep. Lock the settings, so you compare models and not configurations.",
  "Write the decision rule first, and follow it. And score part of the A/B yourself: you know which CUBE or ACI detail is really right.",
  "Next time a new model comes out, the same harness runs it overnight. One command per model, one command for the report.",
 ]),
]

SAY = [
    ("IFEval", "I.F. Eval"),
    ("A/B", "A-B"),
    ("16,384", "sixteen thousand three hundred eighty-four"),
    ("18100", "eighteen one hundred"),
    ("HumanEval+", "HumanEval plus"),
    ("top-p", "top P"), ("top-k", "top K"),
    ("tmux", "T-mux"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
