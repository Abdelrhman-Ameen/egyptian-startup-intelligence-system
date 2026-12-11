# Egyptian Startup Intelligence System

A DEPI R5 - ML Track final project for helping startup founders in Egypt understand their business, compare possible decisions, and find market information that relates to their situation.

A founder can ask how cutting monthly expenses by 20% would change cash balances, why a risk model flags their financial statements, or what the latest market evidence says about their sector.

The diagram below shows the target architecture. The [project documentation (PDF)](docs/project-documentation.pdf) covers the original five-week scope, team responsibilities, data limitations, requirements, and related work.

The first dataset analysis is in the [Spain Technology Ventures EDA notebook](notebooks/01_spain_technology_ventures_eda.ipynb). It covers 175 companies, missing values, class imbalance, and exploratory model comparisons using 150 known outcomes. The [scripts and setup instructions](scripts/README.md) reproduce the analysis. These results describe a historical Spanish sample; they do not establish prediction accuracy for Egyptian startups.

## Run FinChat

Start the local app using the [FinChat setup](src/rag_chat/README.md). In the chat, attach a financial `.xlsx` or `.csv` file, review the mapped values if prompted, then ask about a statement, calculate a ratio, or run a cash-flow scenario. The simulator uses the file as the baseline and applies the requested changes. You can also type figures directly into the chat.

| Working component | Location |
| --- | --- |
| Financial import and normalization | [`src/financial_import`](src/financial_import/) |
| Cash-flow simulation and statement ratios | [`src/simulation`](src/simulation/) |
| Chat, routing, and retrieval | [`src/rag_chat`](src/rag_chat/) |
| Synthetic spreadsheets and live tests | [`data/financial-examples`](data/financial-examples/) and [`tests/simulation_live`](tests/simulation_live/) |

The running app prepares ratios for the planned financial distress model. The architecture below also shows the planned prediction and explanation paths.

## How it works

The router selects the tools a question needs and chooses their order. Financial statements go through import and validation before their amounts can be used in a simulation or turned into model features.

| Question | Route |
| --- | --- |
| How is the Egyptian FinTech market doing? | RAG |
| What happens to my monthly cash balance if I reduce expenses by 25%? | Cash-flow simulation |
| What do my financial ratios suggest about distress risk? | Prediction with SHAP |
| How would a change in the exchange rate affect my cash balance? | RAG for exchange-rate context, then simulation with a stated assumption |
| When does cash fall below my safety threshold, and what funding options could cover the gap? | Simulation, then RAG |
| Assess financial distress and summarize funding conditions in my sector. | Prediction and RAG in parallel |

```mermaid
flowchart TD
    INPUT["Startup Profile + Query<br/>(User Input)"] --> ROUTER["AI Orchestrator / Intent Router"]
    FILES["Financial Statements (Excel / CSV)"] --> IMPORT["Import, Validate and Normalize"]

    ROUTER --> RAG["RAG<br/>Market Evidence"]
    ROUTER --> SIM["Cash-flow Simulation"]
    ROUTER --> ML["Financial Distress<br/>Model + SHAP"]
    IMPORT -.-> SIM
    IMPORT -.-> ML

    subgraph SUPPORT[Supporting Data / Context]
        KB["Knowledge Base<br/>+ Public Web Fallback"]
        ECON["Egyptian Economic Context"]
    end
    KB -.-> RAG
    ECON -.-> RAG
    ECON -.->|Scenario assumptions| SIM

    RAG --> RESULT["Result Fusion + LLM Response"]
    SIM --> RESULT
    ML --> RESULT
    RESULT --> UI["Dashboard + Chat"]
    style SUPPORT fill:transparent,stroke:#94a3b8,stroke-dasharray:5 5
```

Solid arrows show request and result paths. Dotted arrows show data inputs. The router can combine paths when a question needs more than one tool. SHAP explains model scores. The simulation shows its assumptions and the cash-flow changes they produce.

## Startup data

The startup profile will include:

- Revenue, monthly expenses, burn rate, runway, and funding raised.
- Customer count, growth, churn, and retention.
- Founder experience, team size, and startup age.
- Business sector, business model, and geographic market.
- Import dependency and exposure to foreign currency.

Egyptian market conditions also matter. Inflation, exchange rates, interest rates, funding availability, and sector regulations will help put the startup's numbers in context.

## Main components

**Financial distress prediction** starts with a Logistic Regression baseline on ratios from the UCI Polish Companies Bankruptcy dataset. Model tiers use different sets of available ratios and need separate evaluation. Applying the model to Egyptian startups requires local validation.

**Survival analysis** estimates how likely a startup is to remain operational after one, two, three, or five years. It also accounts for companies that are still active when the dataset is collected. Random Survival Forest and Survival Gradient Boosting are possible approaches.

**Growth modeling** looks at revenue growth, customer growth, funding prospects, and expansion potential. We treat growth separately from survival because a startup can stay in business without growing much.

**Cash-flow simulation** compares baseline and scenario cash balances month by month. It applies scenarios such as delayed collections, changes in spending, and exchange-rate shocks using the amounts and assumptions supplied for the run.

**Explainability** uses SHAP to show how each feature contributed to a model score. These contributions describe the model's behavior.

**RAG** retrieves evidence from the knowledge base and can search public sources when local evidence is insufficient. Responses cite the evidence used. Financial statements are processed through the financial input path.

The [local RAG chatbot](src/rag_chat/README.md) includes local Ollama generation, hybrid retrieval, public web fallback and calculations from user-supplied figures. The [knowledge base](knowledge_base/README.md) documents its sources and refresh commands.

**The AI orchestrator, result fusion layer, and LLM interface** connect these components. The orchestrator selects and orders the calls, including any information passed between RAG and simulation. Result fusion brings the outputs together. The models produce the numerical estimates, retrieval supplies external evidence, and the LLM turns the results into an understandable response.

**The dashboard** will show risk, survival probabilities, growth potential, the main contributing factors, scenario comparisons, and supporting market reports.

The final model choices will depend on the data and evaluation results.

## Branches

| Branch | Work area |
| --- | --- |
| `main` | Stable version of the project |
| `develop` | Integration of completed work |
| `feature/data-pipeline` | Startup data, validation, and feature preparation |
| `feature/intent-router` | Intent detection and workflow orchestration |
| `feature/prediction-engine` | Risk prediction models |
| `feature/survival-analysis` | Survival models |
| `feature/growth-model` | Growth prediction |
| `feature/simulation-engine` | What-if scenarios |
| `feature/explainable-ai` | Prediction explanations |
| `feature/rag-system` | Document processing, retrieval, and market answers |
| `financial-excel-import` | Spreadsheet normalization and review |
| `feature/finchat-integration` | FinChat with retrieval, financial import, and simulation |
| `feature/egypt-context` | Egyptian economic and sector data |
| `feature/result-fusion` | Combining model results and retrieved evidence |
| `feature/llm-interface` | Chat interface and response generation |
| `feature/dashboard` | Dashboard and scenario views |

Work on the branch for your component, then open a pull request into `develop`. Once the integrated work is ready, merge it into `main`.

```bash
git switch feature/finchat-integration
```

The integration branch contains the runnable app and its acceptance suite.
## InfoGraph 
![Project Screenshot](docs/Egyptian%20Startup%20Intelligence%20System%20%E2%80%94%20DEPI%20Roadmap%20-%20slide%201.png)
## Next steps

1. Agree on the input fields, prediction targets, and available datasets.
2. Build and evaluate baseline risk and survival models.
3. Add growth prediction, explanations, and scenario comparisons.
4. Prepare the RAG knowledge base and Egyptian economic data.
5. Connect the components through the router and result fusion layer.
6. Build the dashboard and chat interface, then test complete user requests.

Model results will be estimates, and what-if scenarios will depend on their assumptions. We will need to validate the models and keep market sources up to date before relying on the results.
