# Gillestugan mot Jev

Hackathon prototype. Each person in the room gets one contested Christmas
claim ("Die Hard is a Christmas movie.") and answers yes or no. Then the
decision model Jev is asked, live, how likely a random person in the room is
to say yes. The page shows Jev's number and response time, and ends with a
leaderboard: whoever Jev was most wrong about wins.

## Run it

Needs Python 3.8+ (standard library only) and a browser.

1. Copy `.env.example` to `.env` and add an OpenRouter key. `.env` is git-ignored.
2. `python fetch.py --test` sends one claim and prints the raw response.
3. `python fetch.py` sends all twelve claims in one request and writes
   `results.json` and `results.js`. These are the cached fallback answers.
4. `python server.py`, then open http://127.0.0.1:8000.

Type one name per line, press Start, click each person's answer, then show
the results. Names are kept in the browser's localStorage only. They are
never sent to Jev and never written to the repo.

Without network: if Jev does not answer within 5 seconds the page shows the
cached answer, marked "cached". Opening `index.html` straight from disk also
works, with cached answers only and no key.

## How Jev is asked

One POST per claim to the OpenRouter Decisions API (`/api/alpha/decisions`),
model `typesafe/jev-1.13`, one `noul` question: "Would a randomly chosen
person in the room answer yes to the claim ...?" The room is described in
general terms in `state`. `server.py` holds the key; the browser never sees it.

## What is measured

- **Gap per claim:** distance in percentage points between the answer
  (yes = 100, no = 0) and Jev's probability. The largest gap wins.
- **Average gap** (always guessing 50 % gives 50) and **right side**: claims
  where Jev was on the same side of 50 % as the answer.
- **Response time:** milliseconds for the whole round trip from this machine.

## What this does not show

- It is not a calibration test: there is one yes or no per claim.
- Jev estimates a random person in the room, not the named individual. A
  large gap can mean an unusual answer, not a wrong model.
- Claims are hand-picked and dealt in list order, and people hear each other.
- The response time includes connection setup, network and OpenRouter. It is
  not Jev's own inference time.
