# Where knowledge lives

Each fact goes in one of three places.

| Ask | Then it belongs in | Example here |
|---|---|---|
| Is it exact, does it link named things, and is one answer right? | **Ontology** | `nrf52840dk` has the chip `nrf52840`, whose label is `platform: nRF` |
| Is it prose, or useful by similarity? | **Search index** | Past issues, documentation pages |
| Is it a rule about how to behave? | **Prompt** | "Do not promise a fix or a date" |

Facts are never written into a prompt: they would go stale there and nobody could query them.

## The ontology

`data/ontology/zephyr.ttl` is generated from Zephyr's own `board.yml`, `soc.yml`, driver files and `MAINTAINERS.yml`. Nothing is typed in by hand.

```mermaid
flowchart LR
  Board -->|hasSoc| Soc -->|partOf| Series -->|partOf| Family
  Soc -->|platformLabel| P[Label]
  Soc -->|madeBy| Vendor
  Board -->|madeBy| Vendor
  Driver -->|areaLabel| L[Label]
```

A board's platform label follows its chip, not its maker: an Arduino board with a Nordic chip is `platform: nRF`.

## Consistency rules, checked by tests

- Every board has a chip.
- Every chip on a board has a maker.
- Every driver has an area.
- Nothing is part of itself.
