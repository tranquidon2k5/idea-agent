# Ideation Agent — Hướng dẫn cho Claude Code

## Mục tiêu
Xây dựng một **Research Ideation Agent** lấy cảm hứng từ paper "The AI Scientist-v2" (Sakana AI, 2025).
Agent nhận một research topic, tìm kiếm literature liên quan, sinh ra N ý tưởng nghiên cứu mới,
kiểm tra tính novelty, chấm điểm và xuất kết quả có cấu trúc.

**LLM backend:** OpenAI API (`gpt-4o-mini` mặc định, đổi sang `gpt-4o` qua `.env` khi cần chất lượng cao hơn).

---

## Cấu trúc project cần tạo

```
ideation_agent/
├── CLAUDE.md                  ← file này
├── .env.example               ← template biến môi trường
├── requirements.txt
├── main.py                    ← entry point CLI
├── agent/
│   ├── __init__.py
│   ├── ideation_agent.py      ← orchestrator chính
│   ├── llm.py                 ← wrapper gọi OpenAI API
│   ├── literature.py          ← tìm kiếm paper (Semantic Scholar + arXiv fallback)
│   ├── idea_generator.py      ← sinh ideas
│   ├── novelty_checker.py     ← kiểm tra novelty
│   └── scorer.py              ← chấm điểm ideas
├── prompts/
│   ├── idea_generation.txt    ← system prompt sinh idea
│   ├── novelty_check.txt      ← system prompt check novelty
│   └── scoring.txt            ← system prompt chấm điểm
└── output/                    ← thư mục chứa kết quả (tạo tự động)
```

---

## Yêu cầu từng module

### `requirements.txt`
```
openai>=1.30.0
requests>=2.31.0
python-dotenv>=1.0.0
rich>=13.0.0
```

### `.env.example`
```
OPENAI_API_KEY=your_openai_key_here
OPENAI_MODEL=gpt-4o-mini          # đổi thành gpt-4o khi cần chất lượng cao hơn
S2_API_KEY=                        # optional — để trống dùng public API (rate limited)
```

---

## Chi tiết từng file cần implement

### `agent/llm.py`
Wrapper trung tâm — tất cả module khác đều gọi qua đây, không gọi OpenAI trực tiếp.

```python
def call_llm(
    system_prompt: str,
    user_message: str,
    model: str = None,        # None → đọc từ env OPENAI_MODEL, default gpt-4o-mini
    max_tokens: int = 1000,
    expect_json: bool = True  # nếu True: dùng response_format={"type": "json_object"}
) -> str:
    """
    Gọi OpenAI Chat Completions API.
    
    - Đọc OPENAI_API_KEY từ env (load_dotenv())
    - Nếu model=None: dùng os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    - Nếu expect_json=True: thêm response_format={"type": "json_object"}
      (đảm bảo output luôn là valid JSON)
    - Retry 1 lần nếu gặp RateLimitError (sleep 10s trước khi retry)
    - Return: response content string
    
    Ví dụ:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            max_tokens=max_tokens,
            response_format={"type": "json_object"} if expect_json else NOT_GIVEN
        )
        return response.choices[0].message.content
    """
```

> **Lưu ý:** `response_format={"type": "json_object"}` chỉ hoạt động với
> `gpt-4o`, `gpt-4o-mini`, `gpt-4-turbo`. Với model khác thì không truyền tham số này.
> Khi dùng json_object mode, system prompt BẮT BUỘC phải có từ "JSON" (đã có sẵn trong tất cả prompts).

---

### `agent/literature.py`
Chức năng: tìm kiếm paper liên quan đến topic.

```python
def search_semantic_scholar(query: str, limit: int = 20) -> list[dict]:
    """
    Endpoint: https://api.semanticscholar.org/graph/v1/paper/search
    Params: query=query, limit=limit, fields=title,abstract,year,authors,citationCount
    Headers: {"x-api-key": S2_API_KEY} nếu có trong env
    
    Return: list of {
        "title": str,
        "abstract": str,
        "year": int,
        "authors": str,       # join tên tác giả bằng ", "
        "citation_count": int
    }
    
    Nếu status 429: sleep 5s, retry 1 lần. Nếu vẫn fail: raise exception.
    """

def search_arxiv(query: str, limit: int = 20) -> list[dict]:
    """
    Fallback không cần API key.
    Endpoint: http://export.arxiv.org/api/query
    Params: search_query=query, max_results=limit, sortBy=relevance
    Parse XML dùng xml.etree.ElementTree (stdlib).
    Return: cùng format như search_semantic_scholar()
    """

def get_literature_context(topic: str, limit: int = 15) -> str:
    """
    1. Thử search_semantic_scholar(topic, limit)
    2. Nếu fail → fallback search_arxiv(topic, limit)
    3. Sort theo citation_count descending
    4. Format: "[1] Title (Year) — Abstract truncated 200 chars...\n[2] ..."
    Return: formatted string, hoặc "No papers found." nếu cả hai fail
    """
```

---

### `agent/idea_generator.py`

```python
def generate_ideas(
    topic: str,
    literature_context: str,
    num_ideas: int = 5,
    model: str = None
) -> list[dict]:
    """
    Đọc system prompt từ prompts/idea_generation.txt
    
    User message:
        Research Topic: {topic}
        
        Related Literature:
        {literature_context}
        
        Generate exactly {num_ideas} novel research ideas.
    
    Gọi llm.call_llm(system_prompt, user_message, model=model, expect_json=True)
    
    Parse JSON — OpenAI json_object mode trả về object, không phải array.
    Yêu cầu format:
    {
      "ideas": [
        {
          "title": "...",
          "problem": "Vấn đề hiện tại cần giải quyết",
          "proposed_approach": "Phương pháp đề xuất cụ thể",
          "expected_contribution": "Đóng góp kỳ vọng",
          "keywords": ["kw1", "kw2", "kw3"],
          "difficulty": "low|medium|high"
        }
      ]
    }
    
    Return: ideas list. Nếu parse lỗi: raise ValueError với message rõ ràng.
    """
```

**`prompts/idea_generation.txt`:**
```
You are a creative research scientist specializing in identifying novel research directions.

Given a research topic and related papers, generate novel research ideas that:
1. Address clear gaps or limitations in the existing literature
2. Are technically feasible with current methods
3. Are distinct from each other and from existing work
4. Have specific, concrete proposed approaches (not vague)

IMPORTANT:
- Do NOT rephrase or incrementally extend existing papers
- Combine concepts in non-obvious ways
- Be concrete about methodology, not just high-level goals

Respond ONLY with a valid JSON object in this exact format:
{
  "ideas": [
    {
      "title": "Short descriptive title",
      "problem": "What specific problem does this address?",
      "proposed_approach": "Concrete methodology and techniques",
      "expected_contribution": "What will this contribute if successful?",
      "keywords": ["keyword1", "keyword2", "keyword3"],
      "difficulty": "low|medium|high"
    }
  ]
}
```

---

### `agent/novelty_checker.py`

```python
def check_novelty(
    idea: dict,
    literature_context: str,
    model: str = None
) -> dict:
    """
    Đọc system prompt từ prompts/novelty_check.txt
    
    User message:
        Idea to evaluate:
        Title: {idea['title']}
        Problem: {idea['problem']}
        Approach: {idea['proposed_approach']}
        
        Existing Literature:
        {literature_context}
    
    Gọi llm.call_llm(..., expect_json=True)
    
    Response format:
    {
      "is_novel": true,
      "novelty_score": 0.75,
      "similar_papers": ["Paper title if overlap found"],
      "reasoning": "Brief explanation"
    }
    
    Nếu parse lỗi: return {"is_novel": True, "novelty_score": 0.5,
                           "similar_papers": [], "reasoning": "Parse error — defaulting to novel"}
    """

def filter_novel_ideas(
    ideas: list[dict],
    literature_context: str,
    threshold: float = 0.4,
    model: str = None
) -> list[dict]:
    """
    Với mỗi idea: gọi check_novelty(), in tiến độ ra terminal.
    Giữ lại ideas có novelty_score >= threshold.
    Gắn: idea["novelty"] = novelty_result
    Return: filtered list
    """
```

**`prompts/novelty_check.txt`:**
```
You are a rigorous peer reviewer assessing research novelty.

Evaluate whether the proposed research idea is genuinely novel compared to the existing literature.

Scoring guide:
- 0.0-0.3: Minor variation of existing work, not novel
- 0.4-0.6: Some novel elements but heavily overlaps with prior work
- 0.7-0.8: Genuinely novel combination or direction
- 0.9-1.0: Highly original, no close precedent found

Be strict. When in doubt, score lower.

Respond ONLY with a valid JSON object:
{
  "is_novel": true,
  "novelty_score": 0.0,
  "similar_papers": ["list of similar paper titles if any"],
  "reasoning": "One paragraph explanation"
}
```

---

### `agent/scorer.py`

```python
def score_idea(idea: dict, model: str = None) -> dict:
    """
    Đọc system prompt từ prompts/scoring.txt
    
    User message:
        Title: {idea['title']}
        Problem: {idea['problem']}
        Approach: {idea['proposed_approach']}
        Expected Contribution: {idea['expected_contribution']}
        Difficulty: {idea['difficulty']}
    
    Gọi llm.call_llm(..., expect_json=True)
    
    Response format từ model:
    {
      "feasibility": 7,
      "impact": 8,
      "clarity": 9,
      "summary": "One sentence assessment"
    }
    
    Sau khi nhận response, tính total trong Python (KHÔNG để model tính):
        novelty_10 = round(idea["novelty"]["novelty_score"] * 10, 1)
        total = round(
            novelty_10  * 0.35 +
            feasibility * 0.25 +
            impact      * 0.25 +
            clarity     * 0.15,
            2
        )
    
    Return: {
        "novelty": novelty_10,
        "feasibility": feasibility,
        "impact": impact,
        "clarity": clarity,
        "total": total,
        "summary": summary
    }
    """

def rank_ideas(ideas: list[dict], model: str = None) -> list[dict]:
    """
    Gọi score_idea() cho từng idea, in tiến độ ra terminal.
    Gắn: idea["score"] = score_result
    Sort descending theo idea["score"]["total"]
    Return: sorted list
    """
```

**`prompts/scoring.txt`:**
```
You are an experienced research grant officer evaluating research proposals.

Score the research idea on THREE dimensions (integer 0-10 each):
- feasibility: Can this realistically be implemented with current technology and a small team?
  (10 = straightforward, 0 = practically impossible today)
- impact: If successful, how significant is the contribution to the field?
  (10 = field-changing, 0 = marginal improvement)
- clarity: Is the proposed approach specific and actionable, not vague?
  (10 = crystal clear methodology, 0 = hand-wavy and undefined)

Do NOT score novelty — it is assessed separately.

Respond ONLY with a valid JSON object:
{
  "feasibility": 0,
  "impact": 0,
  "clarity": 0,
  "summary": "One sentence capturing the key strength or weakness"
}
```

---

### `agent/ideation_agent.py`

```python
class IdeationAgent:
    def __init__(self, config: dict):
        """
        config keys:
          - topic: str (required)
          - num_ideas: int (default 5)
          - novelty_threshold: float (default 0.4)
          - model: str (default None → đọc từ env OPENAI_MODEL)
          - output_dir: str (default "output/")
        """

    def run(self) -> dict:
        """
        [1/4] Searching literature...
            context = literature.get_literature_context(topic, limit=15)
        
        [2/4] Generating {num_ideas} ideas...
            ideas = idea_generator.generate_ideas(topic, context, num_ideas, model)
        
        [3/4] Checking novelty...
            novel_ideas = novelty_checker.filter_novel_ideas(ideas, context, threshold, model)
            In: "{len(novel_ideas)}/{len(ideas)} ideas passed novelty check"
            Nếu rỗng: print warning, return {"ideas": [], "topic": topic, ...}
        
        [4/4] Scoring and ranking...
            ranked = scorer.rank_ideas(novel_ideas, model)
            self._save_output(ranked, context, len(ideas))
        
        Return: {
            "ideas": ranked,
            "topic": topic,
            "total_generated": len(ideas),
            "passed_novelty": len(novel_ideas)
        }
        """

    def _save_output(self, ideas: list[dict], literature_context: str, total_generated: int):
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = topic[:30].replace(" ", "_").lower()
        base_name = f"{timestamp}_{slug}"
        
        Lưu 2 file:
        
        1. {output_dir}/{base_name}.json
        {
          "topic": "...",
          "model": "...",
          "generated_at": "ISO timestamp",
          "stats": {"total_generated": N, "passed_novelty": M},
          "ideas": [ full idea dicts ]
        }
        
        2. {output_dir}/{base_name}.md
        # Research Ideas: {topic}
        *Generated: {datetime} | Model: {model}*
        
        ## Summary
        - Ideas generated: N | Passed novelty: M
        
        ## Results
        
        ### #1. {title}  (Score: {total}/10)
        
        | Criterion   | Score  |
        |-------------|--------|
        | Novelty     | X/10   |
        | Feasibility | X/10   |
        | Impact      | X/10   |
        | Clarity     | X/10   |
        
        **Problem:** ...
        **Approach:** ...
        **Expected contribution:** ...
        **Assessment:** ...
        **Keywords:** `kw1`, `kw2`
        **Difficulty:** medium
        
        ---
        (lặp cho mỗi idea theo thứ tự rank)
        """
```

---

### `main.py`

```python
# CLI dùng argparse:
#
# python main.py --topic "efficient training of large language models"
#                --num-ideas 5
#                --novelty-threshold 0.4
#                --model gpt-4o-mini
#                --output-dir output/
#
# Sau khi run() xong, hiển thị bảng rich:
#
# ┌────────────────────────────────────────────────────────────┐
# │         Top Research Ideas: {topic}                        │
# ├────┬─────────────────────────┬────────┬──────┬────────────┤
# │ #  │ Title                   │ Score  │ Nov. │ Assessment │
# ├────┼─────────────────────────┼────────┼──────┼────────────┤
# │ 1  │ ...                     │ 8.4/10 │ 8.5  │ ...        │
# └────┴─────────────────────────┴────────┴──────┴────────────┘
#
# Sau đó in đường dẫn 2 file output.
```

---

## Lưu ý khi implement

### Error handling
- Tất cả API call phải có try/except
- `openai.RateLimitError`: sleep 10s, retry 1 lần
- `openai.APIError`: raise với message rõ ràng
- JSON parse lỗi: log warning, dùng default value an toàn
- Semantic Scholar 429: sleep 5s, retry → fallback arXiv

### Ước tính chi phí (gpt-4o-mini, 5 ideas)
| Bước | Calls | Chi phí |
|---|---|---|
| Generate ideas | 1 | ~$0.001 |
| Novelty check × 5 | 5 | ~$0.003 |
| Scoring × 5 | 5 | ~$0.003 |
| **Tổng** | **11** | **~$0.007/run** |

### Không cần implement
- Database, Web UI, async/parallel calls, authentication

---

## Test sau khi implement

```bash
# 1. Cài dependencies
pip install -r requirements.txt

# 2. Set API key
cp .env.example .env
# Điền OPENAI_API_KEY vào .env

# 3. Chạy thử (3 ideas để tiết kiệm)
python main.py --topic "improving reasoning in small language models" --num-ideas 3

# 4. Kiểm tra output
ls output/
cat output/*.md
```

## Kết quả kỳ vọng
- Terminal hiển thị bảng top ideas với điểm số
- File `.json` với đầy đủ metadata
- File `.md` có thể đọc trực tiếp
- Pipeline hoàn thành trong ~1-2 phút với gpt-4o-mini
