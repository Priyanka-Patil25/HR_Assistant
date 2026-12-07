# Research Note – HR Policy Assistant

## 1. Chunking: How I Split the Handbook

| Option | How it works | Good for | Problem I found |
|---|---|---|---|
| By section heading | Splits the handbook using numbered headings such as `4.2 Earned leave`. | Preserving policy titles, section numbers and context. | Long sections may contain multiple details. |
| Fixed size (80 words) with 20-word overlap | Divides the handbook into overlapping word windows. | Retrieving information from documents without clear headings. | May separate policy details from their headings and split tables or sentences. |
| Section-based pieces | Divides each section into sentences, bullets and table rows for answer extraction. | Finding specific facts while preserving the original section. | Requires special handling for tables and introductory content. |

**I chose:** Section-heading chunking with sentence, bullet and table-row pieces.

**Because:** HR handbooks contain numbered policy sections. This approach preserves the original structure and helps identify the correct source section. My chunker processes 118 sections across 27 chapters and creates 452 content pieces.

## 2. Retrieval: How I Find the Right Section

| Option | How it works | Good for | Problem I found |
|---|---|---|---|
| Keyword (BM25) | Ranks sections using term frequency and inverse document frequency. | Exact policy terms, numbers and keywords. | May miss questions phrased differently from the handbook. |
| Vector search (embeddings) | Converts text into numerical vectors and retrieves semantically similar content. | Paraphrased questions and semantic matching. | Requires an embedding model and additional processing. |
| Hybrid | Combines keyword retrieval and vector search. | Combining exact keyword matching with semantic similarity. | More complex to implement and tune. |

**I chose:** Custom BM25-based keyword retrieval.

**Because:** It is lightweight and does not require an external embedding model. I improved retrieval using stop-word removal, word normalisation, synonyms, abbreviation expansion, IDF-based coverage and a 3x section-title weight.

I also implemented `tools/compare_retrieval.py` to compare BM25 on whole sections, TF-IDF with cosine similarity on whole sections, and BM25 on fixed 80-word windows with 20-word overlap.

Vector search and hybrid retrieval were considered but not implemented in this version.

## 3. Stopping Made-up Answers

The assistant uses two thresholds:

- `MIN_SCORE = 2.0`: Checks whether the retrieved section has a sufficient BM25 relevance score.
- `MIN_COVERAGE = 0.50`: Checks whether the section covers enough of the important question terms.

If reliable evidence is not available, the assistant responds:

**"The handbook does not cover this. Please ask HR."**

Other safety mechanisms include:

- Superseded policies from Appendix A are excluded from retrieval.
- Instruction-like clauses are removed from employee questions.
- Questions about other people's salary or pay are rejected.
- Two-part questions are split and processed separately.
- The LLM fallback selects only exact sentences or table rows from relevant handbook sections.
- The LLM output is validated for JSON format, section identity, evidence matching and answer length.
- If validation fails or the LLM connection fails, the assistant returns the HR refusal response.

## 4. My Test Set and Accuracy

My main test set is `tests/my_questions.json`, containing 28 questions. It includes direct questions, paraphrased questions, table-based questions, two-part questions, old-policy questions, unsupported questions and trick questions.

### Main test-set results

| Measure | Result |
|---|---:|
| Questions in my test set | 28 |
| Right fact | 23 / 23 (100%) |
| Right section | 23 / 23 (100%) |
| Not covered: said "ask HR" | 5 / 5 (100%) |
| Covered, but said "ask HR" by mistake | 0 / 23 |

### Additional evaluation

| Test | Right fact | Right section | Correct refusal |
|---|---:|---:|---:|
| Fresh questions (13) | 10/10 (100%) | 10/10 (100%) | 3/3 (100%) |
| Holdout questions (14) | 4/10 (40%) | 5/10 (50%) | 4/4 (100%) |
| 30 generated handbooks (840 questions) | 690/690 (100%) | 690/690 (100%) | 150/150 (100%) |

**The questions it gets wrong, and why:**

The holdout evaluation exposed weaknesses in paraphrase handling and answer extraction. Questions about HR response time, motorbike reimbursement, provident fund percentage, course bond and referral bonus were incorrectly refused. The late-arrival question retrieved the correct section but returned an incomplete or incorrect fact.

These errors show that some unseen question wording is not sufficiently matched to the relevant handbook content.

**What I would try next:**

1. Improve synonyms and query expansion for unseen questions.
2. Improve numerical fact and table-row extraction.
3. Investigate the false refusals found in the holdout evaluation.
4. Add more independent paraphrased and multi-part questions.
5. Continue testing without using the holdout set for tuning.

## References

1. Robertson, S. and Zaragoza, H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond.* https://doi.org/10.1561/1500000019
2. Scikit-learn documentation – TF-IDF Vectorizer: https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html
3. Sentence Transformers documentation – Semantic Search: https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html