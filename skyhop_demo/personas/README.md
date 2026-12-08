# SkyHop Air: persona workbooks

One Snowsight worksheet per person. Each shows **their job, what they run, and how to check it**.
Import with **Projects › Worksheets › + › Create from SQL file**. Build the demo first: `cd skyhop_demo && .venv/bin/python prep.py --with-setup` (see `../README.md`).

| Workbook | Who | Their job | Demo moment |
|---|---|---|---|
| `1_maya_data_engineer.sql` | **Maya**, data engineer | One open Iceberg copy · a safe summary with no personal data · access for each team | Before the session |
| `2_lena_ciso.sql` | **Lena**, CISO | Label PII · write the rules once · test who sees what · audit every engine | 1 (rules) and 3 (audit) |
| `3_arjun_data_scientist.sql` | **Arjun**, data scientist | Use the one copy from his own Python tool · write his forecast back | 2 (runs in a **terminal**) |
| `4_raj_head_of_analytics.sql` | **Raj**, head of analytics | One load factor definition · AI assistant that agrees with the dashboard | 4 |

## Order on the day

1. **Maya:** before the talk (or `prep.py`)
2. **Lena · LENA 1–4:** rules once, then test the three people
3. **Arjun:** terminal `ml_job.py`, then `ARJUN 4` to show his results in Snowflake
4. **Lena · LENA 5:** audit trail, including Arjun's refused read
5. **Raj:** dashboard number, then the same question to the AI

## Arjun's access checklist (details in his workbook header)

**Snowflake side**
1. Iceberg tables
2. Snowflake as the catalog
3. A role with `USAGE` + `SELECT ON ICEBERG TABLES` + `CREATE ICEBERG TABLE` on `ML`
4. A service user
5. A key pair

**Rules on what he can read**
6. Tables he reads directly must have **no** policies; protected tables are refused by design.
7. Use an Iceberg version his engine supports.

**Laptop side**
8. The private key
9. The Python env with PyIceberg
10. Horizon endpoint + catalog name + key-pair token + vended credentials
