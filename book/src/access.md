# Access policies

Who can see what is defined in `config/access_policies.yml` and enforced by the compiler on every question. The model is never asked to decide access.

There are two kinds of rule:

- **Denied metrics.** A role cannot query a metric at all. The commercial analyst, for example, does not see the discount rate, which Revenue Management keeps restricted.
- **Row filters.** A role only sees part of the data. The regional manager for Norte only sees Norte, whatever the question asks.

## How the compiler applies them

Row filters are added *after* the plan is read, as query parameters. If a plan asks for something outside the role's scope (a Norte manager asking about Sur), the compiler refuses it with a clear message instead of quietly returning a partial answer. There is no way for the wording of a question to remove a filter, because the filter is not part of anything the model produces.

```text
$ python ask.py --role commercial_analyst "Discount rate by channel"
Your role (commercial_analyst) does not have access to discount rate.
```

Every answer also states the scope that was applied, including filters that came from the role, so a reader never mistakes a regional figure for a national one.

## Roles in this project

{{#include generated/roles.md}}
