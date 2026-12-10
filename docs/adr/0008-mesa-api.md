# ADR-0008: Mesa API used by `mosaic.twin`

- Status: accepted (P16, 10 Dec 2026)
- Library: `mesa==3.5.4` (pinned in `pyproject.toml`, main dependencies, because the API runs scenarios in P17)
- Sources read: mesa.readthedocs.io/stable, "Migration guide" (sections Mesa 3.0 and Mesa 3.5), on 10 Dec 2026.

## What the docs say (Mesa 3.x)

- **Schedulers are gone.** The 3.0 guide replaces `self.schedule = RandomActivation(self)` and
  `self.schedule.step()` with the model's own `AgentSet`: `self.agents.shuffle_do("step")`
  (random activation) or `self.agents.do("step")` (in order). `mesa.time` in 3.5 holds only the
  event-scheduling classes (`Event`, `EventList`, `Schedule`, ...), not activation schedulers.
- **Agents are registered automatically.** `unique_id` is assigned by Mesa; agents are built as
  `MyAgent(model, ...)` with `super().__init__(model)`, and are then in `model.agents`.
- **`super().__init__()` is mandatory** in a `Model`; the seed is passed to it as a keyword.
- Reserved names: Model `agents`, `current_id`, `random`, `running`, `steps`, `time`; Agent
  `unique_id`, `model`. We do not overwrite any of them.
- 3.5 adds `model.schedule_event` / `run_for`; it has no breaking changes. Mesa 4 will remove
  deprecated parts, so the pin matters.

## Exact signatures (local probe, `uv run python`, mesa 3.5.4)

| Call | Signature |
|---|---|
| `mesa.Model.__init__` | `(self, *args, seed: float \| None = None, rng: RNGLike \| SeedLike \| None = None, scenario=None, **kwargs)` |
| `mesa.Agent.__init__` | `(self, model, *args, **kwargs)` |
| `mesa.DataCollector.__init__` | `(self, model_reporters=None, agent_reporters=None, agenttype_reporters=None, tables=None)` |
| `AgentSet.shuffle_do` | `shuffle_do(method, *args, **kwargs)` |

## Behaviour confirmed by the probe

- `super().__init__(rng=7)` gives `model.rng` as a `numpy.random.Generator`; two models built
  with `rng=7` and stepped three times with `self.agents.shuffle_do("step")` produced identical
  DataCollector series, so the activation order is seeded too.
- Five `Agent(model)` calls give `len(model.agents) == 5` and `unique_id`s 1 to 5.

## Decisions

- `CountyTwin.__init__` calls `super().__init__(rng=seed)`; every draw uses `self.rng`.
- Replication `r` uses seed `config.seed + TWIN_SEED_OFFSET + r` (`base_seed + r`, 05 §2).
- `CountyTwin.step()` is `self.agents.shuffle_do("step")`, then `self.datacollector.collect(self)`.
- No scheduler classes, no `next_id()`, no `unique_id` arguments.
