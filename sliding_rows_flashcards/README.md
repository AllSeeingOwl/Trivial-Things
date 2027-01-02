# Sliding Rows Flashcards

A Flask web application that creates interactive "sliding row" flashcards from a CSV file, useful for studying sequences, chains, or conversational segues.

## Features

- Reads data from a CSV file (`Questions_And_Segues.csv` by default).
- Presents data as chains of related concepts.
- Tracks used chains to ensure new content is shown. They are remembered across restarts in a small SQLite database (`state.db` by default; set `DB_FILE` to change it), and the CSV is never changed.
- Provides statistics on total, used, and remaining chains.
- Simple, user-friendly web interface.

## Requirements

- Python 3.10+
- Flask

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Ensure your CSV file is in the root directory (or configure the path using the `CSV_FILE` environment variable).

## Running the App

Start the Flask server:
```bash
python3 sliding_rows_flashcards_app.py
```

By default, the server runs on port `5003` (configurable via the `PORT` environment variable).

Then open your browser and go to:
[http://127.0.0.1:5003](http://127.0.0.1:5003)

## Usage

- The application will load chains from the CSV file.
- Interact with the interface to reveal parts of the chain.
- Mark chains as used to remove them from the active pool.
- Use the reset functionality to clear the used status of all chains.

## Krypton round

A quick-fire variation, named after the general knowledge round of *The Krypton Factor*: each
question contains the last answer, a word from it, or a word that sounds like it.

Open `/krypton`, or choose **Krypton round** on the phone remote. One team plays at a time
against a 60, 90 or 120 second clock. **Right** scores a point; **Wrong / pass** scores nothing.
Both show the answer and move on. When time runs out the question on screen can still be marked,
then the board shows the score and the questions played. Pausing hides the question.

Questions are in `Krypton_Questions.csv` (path configurable with `KRYPTON_CSV_FILE`):

| Column | What it holds |
| --- | --- |
| `Set_ID`, `Order` | which set, and the question's place in it (1 to 25) |
| `Question`, `Answer` | what's asked and the answer |
| `Link` | the text in this question that picks up the last answer (blank for question 1) |
| `Link_From` | only for soundalikes: the word in the last answer that `Link` sounds like |

`test_question_banks.py` checks that every link really is in both places. A set counts as played
once its round starts; **Reset all Krypton sets** brings them back without touching the themed chains.
