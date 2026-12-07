## Your Implementation Notes

### Project Overview

I developed a handbook-based HR Policy Assistant for Tarangini Softworks. It answers employee questions using information from the employee handbook and provides the corresponding section number and title.

The assistant avoids guessing when the handbook does not contain sufficient information. In such cases, it responds:

"The handbook does not cover this. Please ask HR."

### Technologies Used

- Python 3.10+
- BM25-based information retrieval
- Custom text processing and keyword matching
- Ollama with an OpenAI-compatible LLM interface
- Pytest for automated testing
- JSON for test datasets

### How to Run the Project

1. Install Python 3.10 or newer.
2. Install the required dependencies:

```bash
pip install -r requirements.txt
```

3. Generate your employee handbook if it has not already been generated:

```bash
python data/generate.py --me priyankapatil7879@gmail.com
```

4. Run the automated tests:

```bash
python -m pytest -q
```

5. Run the assistant from Python:

```python
from assistant.qa import answer

print(answer("How many earned leave days do I get?"))
print(answer("Does the company pay for my gym?"))
```

6. Evaluate the assistant:

```bash
python tools/evaluate.py
python tools/evaluate.py --file tests/my_fresh_questions.json
python tools/evaluate.py --file tests/my_holdout_questions.json
python tools/evaluate.py --handbooks 30
```

### Main Features Implemented

- Splits the handbook into numbered sections and smaller content pieces.
- Uses BM25 ranking to retrieve relevant handbook sections.
- Supports synonyms, word normalisation and abbreviation expansion.
- Gives additional importance to section-title matches.
- Uses score and coverage thresholds to decide whether sufficient evidence exists.
- Excludes superseded policies from current-policy retrieval.
- Handles multi-part questions and instruction-like content.
- Uses an LLM fallback with evidence validation.
- Returns the answer with its source section or asks the employee to contact HR.

### Challenges and How I Solved Them

**1. Retrieving the correct policy section**

Some questions use different wording from the handbook. I improved retrieval using synonyms, word normalisation, abbreviation expansion and title weighting.

**2. Avoiding unsupported answers**

The assistant sometimes retrieved an unrelated section for an unsupported question. I introduced relevance and coverage checks and restricted the LLM fallback to sufficiently relevant evidence.

**3. Handling old policies**

The handbook contains superseded policy information. I marked Appendix A sections as superseded and excluded them from current-policy retrieval.

**4. Validating LLM responses**

I added checks to ensure that the selected section belongs to the retrieved candidates and that the answer exactly matches an available sentence or table row.

### Evaluation Summary

- 37 automated tests passed.
- Main test set: 100% right facts and sections.
- Fresh questions: 100% right facts and sections.
- 30 generated handbooks: 100% right facts, sections and correct refusals.
- Independent holdout questions: 40% right facts and 50% right sections.

The holdout evaluation revealed that some unseen paraphrased questions are still incorrectly refused or answered incompletely. These limitations are documented in `RESEARCH.md`.

### Future Improvements

- Improve retrieval for unseen paraphrased questions.
- Improve numerical and table-based answer extraction.
- Add more independent test questions.
- Explore vector search and hybrid retrieval.
- Improve multi-part question handling and evaluation.

### AI Tool Usage

I used Claude as a development assistant to understand the project requirements, discuss chunking and retrieval approaches, debug errors, improve test coverage, review evaluation results and prepare documentation.

I reviewed and tested the implementation locally using Python and pytest. I also evaluated the assistant using my own questions, fresh questions, holdout questions and multiple generated handbooks.