"""Generates SkyHop_Quickstart.html from the real repo files (so the code shown never drifts)."""
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parent
D = ROOT / "skyhop_demo"
OUT = ROOT / "SkyHop_Quickstart.html"


def src(rel):
    return html.escape((D / rel).read_text())


def code(text, lang=""):
    return f'<pre class="code" data-lang="{lang}"><code>{text}</code></pre>'


def file_block(rel, lang, open_=False):
    lines = (D / rel).read_text().count("\n") + 1
    return (f'<details class="file"{" open" if open_ else ""}><summary><span class="fname">skyhop_demo/{rel}</span>'
            f'<span class="muted"> · {lines} lines · full file</span></summary>{code(src(rel), lang)}</details>')


def callout(kind, title, body):
    return f'<div class="callout {kind}"><b>{title}</b><div>{body}</div></div>'


STEPS = []


def step(id_, title, minutes, why, body, mindful):
    STEPS.append((id_, title, minutes, why, body, mindful))


# ---------------------------------------------------------------- steps
step("prereqs", "Prerequisites", "5",
     "Snowflake Storage for Iceberg, Horizon's Iceberg REST endpoint and Snowpipe Streaming all have platform requirements. Checking them first avoids failures halfway through.",
     """<ul>
<li>Snowflake account on <b>AWS or Azure</b> (tested on AWS <code>ap-southeast-2</code>)</li>
<li>Roles: <code>SYSADMIN</code>, <code>SECURITYADMIN</code>; <code>ACCOUNTADMIN</code> only for the <code>ACCESS_HISTORY</code> query</li>
<li>Python <b>3.9+</b> (tested 3.9.6), <code>openssl</code>, a browser for SSO sign-in</li>
<li>A connection in <code>~/.snowflake/connections.toml</code> (e.g. <code>[my_account]</code>), or a default connection</li>
<li>No Java needed: the external engine is PyIceberg. Spark is optional and uses the same endpoint</li>
</ul>""" + code(html.escape("""-- quick sanity check in Snowsight
SELECT CURRENT_REGION(), CURRENT_ACCOUNT(),
       LOWER(CURRENT_ORGANIZATION_NAME()||'-'||REPLACE(CURRENT_ACCOUNT_NAME(),'_','-')) AS account_url_id;"""), "sql"),
     ["Snowflake Storage for Iceberg is <b>not available on GCP, government regions or PRC</b>. On those, use an external volume instead.",
      "Tri-Secret Secure accounts may be blocked from creating Snowflake-storage Iceberg tables; check with Support.",
      "Everything created is prefixed <code>SKYHOP_</code>, so it's safe in a shared account."])

step("env", "Python environment", "3",
     "One virtualenv holds PyIceberg (the external engine), the Snowpipe Streaming SDK, the Snowflake connector (for <code>prep.py</code>) and PyJWT (key-pair auth to Horizon).",
     code(html.escape("""cd skyhop_demo
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install "snowflake-connector-python[secure-local-storage]"   # caches the SSO token"""), "bash")
     + file_block("requirements.txt", "text", True),
     ["<b>PyIceberg 0.10</b> is the newest version that installs on Python 3.9. It <b>can't read v3 <code>VARIANT</code></b> or <b>write v3</b>, which is why the data model keeps VARIANT in a separate table.",
      "Without <code>secure-local-storage</code> you'll get a browser SSO prompt on every <code>prep.py</code> run."])

step("keys", "Key pair for the external-engine identity", "2",
     "Arjun's engine and the streaming producer sign in as a <b>service user with key-pair auth</b>. No password or PAT, and key-pair service users don't need a network-policy change to reach Horizon.",
     code(html.escape("""mkdir -p keys
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out keys/skyhop_engine_key.p8 -nocrypt
openssl rsa -in keys/skyhop_engine_key.p8 -pubout -out keys/skyhop_engine_key.pub
chmod 600 keys/skyhop_engine_key.p8

# writes the (git-ignored) SQL that registers the public key
PUB=$(grep -v "PUBLIC KEY" keys/skyhop_engine_key.pub | tr -d '\\n')
printf "USE ROLE SECURITYADMIN;\\nALTER USER SKYHOP_ENGINE_SVC SET RSA_PUBLIC_KEY='%s';\\n" "$PUB" > sql/00b_set_key.sql"""), "bash"),
     ["<b>Never commit <code>keys/</code></b>. The repo's <code>.gitignore</code> excludes it, and <code>00b_set_key.sql</code> too.",
      "Rotating: generate a new pair, regenerate <code>00b_set_key.sql</code>, rerun it. Delete <code>keys/</code> when you tear down."])

step("config", "Point the scripts at your account", "1",
     "The engine scripts talk to Horizon's REST endpoint directly, so they need the account URL identifier and locator, not just a connection name.",
     code(html.escape("""export SKYHOP_CONNECTION=<name in ~/.snowflake/connections.toml>  # optional: omit for your default connection
export SKYHOP_ACCOUNT_URL_ID=<org>-<account>       # lowercase, '_' -> '-' (account_url_id from step 1)
export SKYHOP_ACCOUNT_LOCATOR=<locator>            # SELECT CURRENT_ACCOUNT()"""), "bash")
     + file_block("engine/horizon.py", "python"),
     ["<code>SKYHOP_ACCOUNT_URL_ID</code> and <code>SKYHOP_ACCOUNT_LOCATOR</code> are required: <code>horizon.py</code> stops with a message naming the missing variable. Set them in every terminal you run <code>engine/</code> scripts from.",
      "Horizon IRC base URL: <code>https://&lt;org-acct&gt;.snowflakecomputing.com/polaris/api/catalog</code>; the Iceberg “warehouse” is the <b>database</b> name."])

step("setup", "Platform setup: warehouse, database, roles, service user", "3",
     "Creates the personas (Maya/Lena = <code>SKYHOP_GLOBAL_OPS</code>, regional ops = <code>SKYHOP_AU_OPS</code>, Arjun = <code>SKYHOP_ML_ENGINE</code>, booking engine = <code>SKYHOP_INGEST</code>) and makes <b>Iceberg v3 on Snowflake Storage the database default</b>, what Act 1 calls “set once by the platform team”.",
     code(html.escape(".venv/bin/python prep.py --with-setup     # runs 00_setup + 00b_set_key, then the full reset (next steps)"), "bash")
     + file_block("sql/00_setup.sql", "sql"),
     ["<b>Iceberg tables need their own grants.</b> <code>GRANT … ON FUTURE TABLES</code> does <i>not</i> cover them; the script uses <code>… ICEBERG TABLES</code>.",
      "The XS warehouse auto-suspends after 60s. Only the 1-minute dynamic table keeps work scheduled (see “Before a live run”).",
      "<code>CREATE … IF NOT EXISTS</code> throughout makes setup safe to re-run."])

step("seed", "Seed SkyHop's history", "2",
     "Builds <code>FLIGHTS</code> (20 routes × 60 days) and ~220k synthetic <code>BOOKINGS</code> with PII, plus a <b>demand surge</b> on SYD-MEL / MEL-SYD / SYD-SIN / BNE-AKL and a <b>dip</b> on MEL-OOL in the last 7 days, so the AI question in Act 6 has a real answer. The dip is a <code>DELETE</code>, which exercises Iceberg v3 <b>deletion vectors</b>.",
     code(html.escape(".venv/bin/python prep.py --file sql/02_seed_data.sql   # (also run automatically by prep.py)"), "bash")
     + file_block("sql/02_seed_data.sql", "sql"),
     ["<b>No VARIANT in BOOKINGS, on purpose.</b> Even a <i>dropped</i> VARIANT column stays in Iceberg schema history and breaks PyIceberg 0.10, so the table must be created without one.",
      "Re-seeding <b>recreates BOOKINGS, which detaches the policies</b> (that's how the reset gets Act 3 ready to run live) and invalidates the stream and dynamic table, so step 7 must follow.",
      "Data uses <code>RANDOM()</code>: counts and percentages shift slightly after every reset."])

step("prebuild", "Pre-build the change stream and data product", "1",
     "<code>BOOKINGS_CHANGES</code> (stream) shows v3 <b>row lineage</b> change tracking. <code>ROUTE_DAILY_DEMAND</code> is a <b>dynamic Iceberg table</b>, incremental and PII-free: the governed product an external engine is <i>allowed</i> to read directly.",
     file_block("sql/04_prebuild_products.sql", "sql", True),
     ["The dynamic table is owned by <code>SYSADMIN</code>; the row access policy lets SYSADMIN through, so the product stays complete after Act 3.",
      "<code>GRANT SELECT ON DYNAMIC TABLE</code> is a separate grant type too."])

step("mljob1", "Run the external ML job once", "1",
     "The semantic view in the next step references <code>ML.ROUTE_DEMAND_FEATURES</code>, a table that <b>only the external engine creates</b> through Horizon. So it has to exist first.",
     code(html.escape("cd engine && ../.venv/bin/python ml_job.py && cd ..   # (prep.py does this for you)"), "bash")
     + file_block("engine/ml_job.py", "python"),
     ["Before Act 3's policies exist, step 1 of the job prints <b>“raw read succeeded: governance gap”</b>. That's expected: it shows the governance gap before any policy exists.",
      "PyIceberg writes the features table as <b>Iceberg v2</b>; Horizon serves v2 and v3 side by side.",
      "Iceberg decimals arrive in pandas as Python <code>Decimal</code>; the job casts them to float."])

step("ai", "Semantic view + Cortex Agent", "2",
     "Defines <b>one</b> <code>load_factor</code> (seats sold / seats available) that BI, ML and AI all use, then exposes it to the <b>SkyHop Route Assistant</b> agent.",
     code(html.escape(".venv/bin/python prep.py   # full reset = steps 6-9 in order, ~3 min"), "bash")
     + file_block("sql/06_act6_ai.sql", "sql"),
     ["A metric that shares a name with a column (e.g. <code>revenue_aud</code>) fails with <b>“Cyclic reference”</b>. Facts, dimensions and metrics need distinct names.",
      "The agent runs with the caller's role, so governance on the base tables still applies."])

# live acts
step("act1", "Live · Act 1: one command, open table", "3",
     "Proves that a plain <code>CREATE TABLE</code> now gives you an <b>open Iceberg v3 table on Snowflake Storage</b>: no bucket, no IAM, no external volume, and VARIANT works.",
     file_block("sql/01_act1_create.sql", "sql", True),
     ["Point at <code>external_volume_name = SNOWFLAKE_MANAGED</code>, <code>catalog_name = SNOWFLAKE</code>, <code>iceberg_table_format_version = 3</code>."])

step("act2", "Live · Act 2: stream bookings in", "3",
     "Snowpipe Streaming (high-performance SDK) writes straight into the open table. No staging copy, seconds of latency.",
     code(html.escape("""cd engine
../.venv/bin/python producer.py --rate 200 --seconds 90
# in Snowsight, twice:  SELECT COUNT(*) FROM SKYHOP_DEVDAYS.CORE.BOOKINGS;"""), "bash")
     + file_block("engine/producer.py", "python"),
     ["Uses the default pipe <code>BOOKINGS-STREAMING</code> and role <code>SKYHOP_INGEST</code> (INSERT only).",
      "Ctrl-C flushes and closes cleanly. The SDK prints INFO logs; filter with <code>| grep -v \" INFO \"</code>."])

step("act3", "Live · Act 3: govern once", "4",
     "Tags PII, adds a <b>masking policy</b> (passport, email) and a <b>row access policy</b> (AU_OPS sees AU origins only), then runs the same query as two roles.",
     file_block("sql/03_act3_govern.sql", "sql", True),
     ["Safe to re-run: it detaches existing policies first.",
      "<code>USE SECONDARY ROLES NONE</code> matters. Without it your other roles leak into the test and AU_OPS may appear to see everything.",
      "Tested: GLOBAL_OPS ≈ 220k rows / 9 origins / raw PII · AU_OPS ≈ 159k / 5 origins / <code>***MASKED***</code>."])

step("act4", "Live · Act 4: an external engine hits the same rulebook", "5",
     "The key moment. PyIceberg, with <b>no Snowflake driver and no warehouse</b>, asks Horizon for policy-protected BOOKINGS and is <b>refused the raw files</b>. It then reads the PII-free products directly and <b>writes</b> features back.",
     code(html.escape("cd engine && ../.venv/bin/python ml_job.py"), "bash")
     + code(html.escape("""▶ 1) Try to read raw CORE.BOOKINGS (passport + email are policy-protected)
  ✔ DENIED by Horizon: OSError: ... AWS Error ACCESS_DENIED during HeadObject ...
▶ 2) Read governed, PII-free data products directly (no copy, no warehouse)
  FLIGHTS: 1,200 rows   ROUTE_DAILY_DEMAND: 1,200 rows
▶ 3) Compute route demand features
  MEL-SYD ... 23.41 RISING · SYD-SIN ... 23.03 RISING · SYD-MEL ... 19.85 RISING ...
▶ 4) WRITE features back to Horizon as Iceberg table ML.ROUTE_DEMAND_FEATURES
  ✔ wrote 20 rows"""), "output"),
     ["What's shown is the <b>denial path</b>. Getting <i>masked rows</i> inside Spark needs the Snowflake Spark connector (GA) or the Scan Plan API (preview); neither is used in this demo.",
      "Metadata still loads for the protected table; only file access is refused. Design PII-free data products for external engines.",
      "Run it once ~30 min <i>before</i> Act 5 as well, so the audit already has rows."])

step("act5", "Live · Act 5: changes and audit", "3",
     "Shows v3 change tracking (stream INSERT/DELETE counts), the dynamic table's incremental refreshes, and <b>Lena's single audit view</b>: every external read, write <i>and the denied attempt</i>, filtered on <code>event_source = 'horizon_irc'</code>.",
     file_block("sql/05_act5_changes_audit.sql", "sql", True),
     ["<code>ACCOUNT_USAGE.ACCESS_HISTORY</code> has ingestion latency (minutes in testing, can be longer). Pre-run Act 4.",
      "Needs <code>ACCOUNTADMIN</code>, or a role granted <code>IMPORTED PRIVILEGES</code> on the SNOWFLAKE database."])

step("act6", "Live · Act 6: AI on the same copy", "2",
     "Same governed number for people and AI: the semantic view query and the agent both report SYD-MEL ≈ <b>97%</b>, and the agent flags rising routes from features the external engine wrote minutes earlier.",
     code(html.escape("""Snowsight › AI & ML › Agents › SkyHop Route Assistant
"What is the load factor for SYD-MEL this week, and which Australian routes show rising demand?"

-- or run PART B of sql/06_act6_ai.sql (SEMANTIC_VIEW query + DATA_AGENT_RUN)"""), "text"),
     ["Agent answers vary a little in wording; the numbers come from the semantic view, so they match."])

step("personas", "Optional · walk through it as each person", "15",
     "The same demo, told from each character's point of view: one Snowsight worksheet per person showing their job, what they run and how to check it. Useful for self-paced learning or a team walkthrough.",
     """<div class="table-wrap"><table>
<thead><tr><th>Workbook</th><th>Who</th><th>Their job</th></tr></thead><tbody>
<tr><td><code>1_maya_data_engineer.sql</code></td><td>Maya, data engineer</td><td>One open Iceberg copy · a safe summary with no personal data · access for each team</td></tr>
<tr><td><code>2_lena_ciso.sql</code></td><td>Lena, CISO</td><td>Label PII · write the rules once · test who sees what · audit every engine</td></tr>
<tr><td><code>3_arjun_data_scientist.sql</code></td><td>Arjun, data scientist</td><td>Use the one copy from his own Python tool · write his forecast back (terminal step)</td></tr>
<tr><td><code>4_raj_head_of_analytics.sql</code></td><td>Raj, head of analytics</td><td>One load factor definition · an AI assistant that agrees with the dashboard</td></tr>
</tbody></table></div>
<p>Import each with <b>Projects › Worksheets › + › Create from SQL file</b>. Order: Maya → Lena 1–4 → Arjun (terminal, then ARJUN 4) → Lena 5 → Raj.</p>"""
     + file_block("personas/README.md", "text")
     + file_block("personas/1_maya_data_engineer.sql", "sql")
     + file_block("personas/2_lena_ciso.sql", "sql")
     + file_block("personas/3_arjun_data_scientist.sql", "sql")
     + file_block("personas/4_raj_head_of_analytics.sql", "sql"),
     ["Build first with <code>prep.py</code> (steps 5–9). The workbooks use the same objects; they don't create a second copy.",
      "Lena's workbook applies the policies, so it replaces Act 3. Run <code>prep.py</code> again to start over with policies off.",
      "<code>USE SECONDARY ROLES NONE</code> is there on purpose, so each person only gets their own role's access."])

step("before", "Before a live run: checklist", "10",
     "The live sequence depends on state: policies off at the start, the dynamic table running, and audit rows already ingested.",
     """<ol>
<li><code>.venv/bin/python prep.py</code> (full reset, ~3 min)</li>
<li><code>ALTER DYNAMIC TABLE SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND RESUME;</code> (it's suspended between rehearsals)</li>
<li>~30 min before: run Act 3 + Act 4 once so <code>horizon_irc</code> rows (including the denied read) are in ACCESS_HISTORY, then <code>prep.py</code> again if you want policies off for a live Act 3</li>
<li>Open worksheets: <code>01</code>, <code>03</code>, <code>05</code>, <code>06</code> Part B · open the agent UI · two terminals in <code>engine/</code></li>
<li>Presenting it? Record a backup video of every act</li>
</ol>""",
     ["Running <code>prep.py</code> <b>after</b> pre-running Act 4 still keeps the old ACCESS_HISTORY rows: audit history survives a data reset.",
      "Run order matters: Act 4 before Act 3 shows the <i>gap</i>; after Act 3 it shows the <i>denial</i>."])

step("teardown", "Cost hygiene and teardown", "1",
     "Stop background spend, and remove everything when you're done.",
     code(html.escape("""-- between rehearsals
ALTER DYNAMIC TABLE SKYHOP_DEVDAYS.CORE.ROUTE_DAILY_DEMAND SUSPEND;
ALTER WAREHOUSE SKYHOP_DEMO_WH SUSPEND;"""), "sql")
     + file_block("sql/99_teardown.sql", "sql", True)
     + code(html.escape("rm -rf skyhop_demo/keys   # after teardown"), "bash"),
     ["Teardown is <b>irreversible</b>: it drops the database, warehouse, service user and all four roles.",
      "External-engine reads of Snowflake Storage are billed per request; the Snowflake engine's requests are bundled."])


PLAIN = {
    "prereqs": "Check your Snowflake account and laptop can run everything that follows.",
    "env": "Install the Python libraries for Arjun's tool, the streaming feed and the reset script into one isolated environment.",
    "keys": "Create a private/public key pair. Arjun's tool and the streaming feed use it to sign in, instead of a password.",
    "config": "Tell the scripts which Snowflake account to talk to.",
    "setup": "Create the warehouse, database, the four roles (one per character) and the service user, and make every new table Iceberg v3 by default.",
    "seed": "Fill the airline with fake history: flights, ~220k bookings with personal data, a recent holiday surge and one quieter route.",
    "prebuild": "Build a change log on bookings, and a daily route summary with no personal data that outside tools are allowed to read.",
    "mljob1": "Run Arjun's tool once, so the forecast table it writes exists before the AI assistant is built on top of it.",
    "ai": "Write down what \"load factor\" means once, and create an AI assistant that uses that definition.",
    "act1": "Show that ordinary CREATE TABLE now gives you an open table any engine can read.",
    "act2": "Pour new bookings into that same table in real time.",
    "act3": "Lena writes the privacy rules once. The Australian team now sees only Australian flights, with passport and email hidden.",
    "act4": "Arjun's outside tool asks for raw bookings and is turned away. It uses the safe summary instead and writes its forecast back.",
    "act5": "See what changed in the table, and one audit log of every outside read and write, including the refused attempt.",
    "act6": "Ask the AI assistant. It gives the same number as the dashboard and uses Arjun's forecast.",
    "personas": "Replay the story one character at a time, each in their own Snowsight worksheet.",
    "before": "Get everything into the right state before you run the demo live.",
    "teardown": "Stop anything that costs money, and delete everything when you're finished.",
}

# ---------------------------------------------------------------- page
toc = "".join(f'<li><a href="#{i}"><span class="n">{n}</span>{t}</a></li>' for n, (i, t, *_ ) in enumerate(STEPS, 1))
total = sum(int(m) for *_, m, _, _, _ in [(s[0], s[1], s[2], s[3], s[4], s[5]) for s in STEPS])

sections = []
for n, (id_, title, minutes, why, body, mindful) in enumerate(STEPS, 1):
    live = title.startswith("Live")
    sections.append(f"""
<section id="{id_}" class="step{' live' if live else ''}">
  <div class="stephead"><span class="badge">{n}</span><h2>{title}</h2><span class="dur">⏱ {minutes} min</span></div>
  <p class="plain"><b>In short:</b> {PLAIN[id_]}</p>
  {callout('why', 'Why', why)}
  <div class="body">{body}</div>
  {callout('mind', 'Be mindful of', '<ul>' + ''.join(f'<li>{m}</li>' for m in mindful) + '</ul>')}
</section>""")

import json
META = json.dumps({
    "generated": "2026-12-09",
    "intent": "Step-by-step quickstart for the Dev Days 2026 'One Copy, Many Engines' demo: what to run, why, full scripts, and caveats.",
    "dataSources": [{"type": "file", "path": "skyhop_demo/"}],
    "sections": [{"id": "what", "title": "What we're doing"}] + [{"id": st[0], "title": st[1]} for st in STEPS],
    "producerNotes": "Generated by build_quickstart.py from the actual repo files; re-run it after editing any script.",
}, indent=2)

page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="snowflake-source" content="cortex-agent-authored" />
<title>One Copy, Many Engines</title>
<script type="application/json" id="snowflake-report-metadata">
{META}
</script>
<style>
  :root {{ color-scheme: light dark;
    --bg: light-dark(#f7f9fc,#0b1020); --panel: light-dark(#fff,#121a30); --ink: light-dark(#14213d,#e8edf7);
    --muted: light-dark(#5b6b85,#9aa8c2); --line: light-dark(#dbe3ef,#26324f); --sf:#29b5e8; --deep: light-dark(#0b6e99,#7fd3f3);
    --why: light-dark(#e8f6fd,#0f2a3a); --mind: light-dark(#fff4e5,#2e1f0b); --mindline: light-dark(#f59e0b,#d97706); }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font-family:-apple-system,"Segoe UI",system-ui,sans-serif; line-height:1.55; }}
  .layout {{ display:grid; grid-template-columns: 270px minmax(0,1fr); max-width:1250px; margin:0 auto; }}
  nav {{ position:sticky; top:0; align-self:start; height:100vh; overflow-y:auto; padding:22px 14px; border-right:1px solid var(--line); }}
  nav h3 {{ font-size:13px; text-transform:uppercase; letter-spacing:.1em; color:var(--deep); margin:0 0 10px; }}
  nav ol {{ list-style:none; padding:0; margin:0; }}
  nav a {{ display:flex; gap:8px; padding:6px 8px; border-radius:8px; color:var(--ink); text-decoration:none; font-size:14px; }}
  nav a:hover {{ background:var(--panel); }}
  nav .n {{ min-width:22px; height:22px; border-radius:50%; background:var(--line); display:inline-flex; align-items:center; justify-content:center; font-size:12px; font-weight:700; }}
  main {{ padding: clamp(16px,4vw,40px); min-width:0; }}
  header.hero {{ background:linear-gradient(135deg,#0b6e99,#29b5e8); color:#fff; border-radius:16px; padding:28px; margin-bottom:26px; }}
  header.hero h1 {{ margin:0 0 6px; font-size:clamp(24px,4vw,36px); }}
  header.hero p {{ margin:4px 0; opacity:.95; }}
  .meta {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:14px; }}
  .meta span {{ background:rgba(255,255,255,.18); padding:4px 10px; border-radius:999px; font-size:13px; }}
  .overview {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin-bottom:26px; }}
  .ov {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:14px; }}
  .ov b {{ color:var(--deep); }}
  .flowline {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:14px; margin-bottom:26px; font-family:ui-monospace,Menlo,monospace; font-size:13px; overflow-x:auto; white-space:pre; }}
  section.step {{ background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:20px clamp(14px,3vw,26px); margin-bottom:22px; scroll-margin-top:16px; }}
  section.step.live {{ border-left:5px solid var(--sf); }}
  .stephead {{ display:flex; align-items:center; gap:12px; flex-wrap:wrap; }}
  .stephead h2 {{ margin:0; font-size:clamp(18px,2.4vw,23px); flex:1; }}
  .badge {{ width:34px; height:34px; border-radius:50%; background:var(--sf); color:#04131c; font-weight:800; display:inline-flex; align-items:center; justify-content:center; }}
  .dur {{ font-size:13px; color:var(--muted); }}
  .callout {{ border-radius:10px; padding:10px 14px; margin:14px 0; font-size:15px; }}
  .callout.why {{ background:var(--why); border-left:4px solid var(--sf); }}
  .callout.mind {{ background:var(--mind); border-left:4px solid var(--mindline); }}
  .callout ul {{ margin:6px 0 0; padding-left:20px; }}
  pre.code {{ background:#0f172a; color:#dbeafe; border-radius:10px; padding:14px; overflow-x:auto; font:13px/1.55 ui-monospace,"SF Mono",Menlo,Consolas,monospace; margin:10px 0; position:relative; }}
  pre.code[data-lang]:not([data-lang=""])::before {{ content:attr(data-lang); position:absolute; top:6px; right:10px; font-size:11px; color:#7c8db5; text-transform:uppercase; }}
  details.file {{ border:1px solid var(--line); border-radius:10px; margin:10px 0; }}
  details.file > summary {{ cursor:pointer; padding:10px 14px; font-size:14px; }}
  details.file > summary .fname {{ font-family:ui-monospace,Menlo,monospace; font-weight:600; color:var(--deep); }}
  details.file pre.code {{ margin:0; border-radius:0 0 10px 10px; max-height:520px; }}
  .muted {{ color:var(--muted); }}
  code {{ font-family:ui-monospace,Menlo,monospace; font-size:.92em; }}
  .table-wrap {{ overflow-x:auto; }}
  table {{ border-collapse:collapse; width:100%; font-size:14px; }}
  th,td {{ border-bottom:1px solid var(--line); padding:8px 10px; text-align:left; vertical-align:top; }}
  th {{ color:var(--deep); }}
  section.explain {{ background:var(--panel); border:1px solid var(--line); border-left:5px solid var(--sf); border-radius:14px; padding:20px clamp(14px,3vw,26px); margin-bottom:26px; scroll-margin-top:16px; }}
  section.explain h2 {{ margin:0 0 10px; font-size:clamp(20px,2.6vw,26px); }}
  .concepts {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; margin:14px 0; }}
  .concepts .ov {{ background:var(--why); }}
  p.plain {{ margin:12px 0 0; font-size:16px; }}
  @media (max-width: 860px) {{ .layout {{ grid-template-columns:1fr; }} nav {{ position:static; height:auto; border-right:0; border-bottom:1px solid var(--line); }} }}
</style>
</head>
<body>
<div class="layout">
<nav aria-label="Steps"><h3>Quickstart steps</h3><ol><li><a href="#what"><span class="n">?</span>What we're doing</a></li>{toc}</ol></nav>
<main>
<header class="hero">
  <h1>One Copy, Many Engines</h1>
  <p>Building a multi-engine stack on a <b>single governed data copy</b>: quickstart</p>
  <p style="font-size:14px">Snowflake Dev Days APAC 2026 · Priyanka Srivastava · runs in your own account · all data synthetic</p>
  <div class="meta"><span>⏱ ~{total} min end-to-end</span><span>Iceberg v3</span><span>Snowflake Storage</span><span>Horizon IRC</span><span>Snowpipe Streaming</span><span>Cortex Agent</span></div>
</header>

<section class="explain" id="what">
  <h2>What we're doing</h2>
  <p>SkyHop Air (a made-up airline) has copied its bookings into four systems, so it has four sets of security rules, three different "load factor" numbers and one passport leak. We fix it by keeping <b>one open copy</b> of the data, writing the rules <b>once</b>, and letting every tool (SQL, streaming, an outside Python tool and an AI assistant) use that copy under those rules.</p>
  <div class="concepts">
    <div class="ov"><b>Iceberg v3</b><br>Open table format any engine can read.</div>
    <div class="ov"><b>Snowflake Storage</b><br>Snowflake manages the Iceberg files: no bucket to set up.</div>
    <div class="ov"><b>Horizon Catalog</b><br>Checks who's asking and applies the rules for every engine.</div>
    <div class="ov"><b>Semantic view + agent</b><br>One definition of load factor, shared by people and AI.</div>
  </div>
</section>

<div class="overview">
  <div class="ov"><b>What you'll build</b><br>One Iceberg v3 bookings table on Snowflake Storage, used by SQL, streaming, an external engine and an AI agent.</div>
  <div class="ov"><b>What you'll prove</b><br>Policies written once in Snowflake hold for an external engine; audit covers every engine.</div>
  <div class="ov"><b>What you'll learn</b><br>Iceberg grants, v3 engine-support gaps, data products for external engines, semantic view naming.</div>
</div>

<div class="flowline">  Snowpipe Streaming ─► CORE.BOOKINGS (Iceberg v3, SNOWFLAKE_MANAGED) ─► ROUTE_DAILY_DEMAND (dynamic Iceberg, PII-free)
                               │  masking + row policies                         │
                   Horizon Catalog · Iceberg REST (/polaris/api/catalog)  ◄──────┘
        ┌──────────────┬────────┴────────────┬────────────────────────────┐
   Snowflake SQL   PyIceberg ML job        ACCESS_HISTORY             Semantic view + Cortex Agent
  (Maya, AU ops)  (raw BOOKINGS: DENIED;   (horizon_irc audit)        (one load_factor)
                   writes ML.FEATURES)</div>

<div class="table-wrap" style="margin-bottom:26px"><table>
<thead><tr><th>Phase</th><th>Steps</th><th>Run with</th></tr></thead>
<tbody>
<tr><td>One-time setup</td><td>1–5</td><td>Terminal + <code>prep.py --with-setup</code></td></tr>
<tr><td>Reset (every rehearsal)</td><td>6–9</td><td><code>prep.py</code> (~3 min)</td></tr>
<tr><td>Live demo (≈20 min)</td><td>10–15</td><td>Snowsight worksheets + two terminals in <code>engine/</code></td></tr>
<tr><td>Optional</td><td>16</td><td>Persona workbooks in Snowsight</td></tr>
<tr><td>Ops</td><td>17–18</td><td>Checklist · suspend · teardown</td></tr>
</tbody></table></div>

{''.join(sections)}

<section class="step"><div class="stephead"><h2>Full reset script</h2></div>
{callout('why', 'Why', 'One command rebuilds data, products, the ML features table, the semantic view and the agent in the right dependency order, and leaves policies <i>off</i> so Act 3 can be run live.')}
{file_block("prep.py", "python")}
</section>
<p class="muted" style="font-size:13px">Generated from the repo by <code>build_quickstart.py</code>. Re-run it after changing any script. Feature status reflects Snowflake Summit '26; check against current docs.</p>
</main></div>
</body></html>"""
OUT.write_text(page)
print("wrote", OUT, len(STEPS), "steps")
