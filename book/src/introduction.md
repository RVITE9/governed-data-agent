# Introduction

This book explains how the project turns a question like *"How did net revenue move by region in 2025?"* into a number that Finance, Sales and the leadership team would all accept.

The short version: the hard work is not in the AI. It is in the data foundation underneath it. Definitions agreed once, data that is checked before anyone reads it, and access rules that the model cannot override. The language model only does the part it is good at, understanding the question, and hands everything else to code that can be tested.

## Who this is for

- **Business and data leaders** deciding whether "chat with your data" is ready for their organization. Start with [Architecture](architecture.md) and [How the agent answers](agent.md).
- **Data engineers and analytics engineers** who want to see how the pieces fit. Read the chapters in order.
- **Data owners** who will be asked to sign off on metric definitions. Go to the [Metric catalog](metrics.md).

## What is in the repository

| Folder | What it holds |
|---|---|
| `config/` | Semantic layer, access policies and quality rules. The governed contract. |
| `sql/` | Silver and gold transformations. |
| `gda/` | Pipeline, quality runner, compiler, planner and answer formatting. |
| `evals/` | Question set and scorer for the planner. |
| `tests/` | Governance and planner tests. None of them call the model. |
| `book/` | This book. The catalog and quality chapters are generated from `config/`. |

All data is synthetic and generated with a fixed seed. Brands, customers and figures are invented.
