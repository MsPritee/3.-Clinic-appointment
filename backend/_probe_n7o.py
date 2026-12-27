import psycopg
c = psycopg.connect(host="127.0.0.1", port=55432, user="clinicflow_test_admin", password="test", dbname="clinicflow_rls_test")
for n in ["is_platform_admin","assert_platform_admin","platform_clinic_overview","platform_stats","platform_set_clinic_status"]:
    body = c.execute("select pg_get_functiondef(p.oid) from pg_proc p join pg_namespace ns on ns.oid=p.pronamespace where ns.nspname='app' and p.proname=%s",(n,)).fetchone()[0]
    # print only lines referencing proof/context/trusted/begin
    import re
    interesting = [ln for ln in body.splitlines() if re.search(r'proof|context|trusted_|begin_|request_context|session_context', ln, re.I)]
    print(f"=== {n}: interesting lines ===")
    for ln in interesting:
        print("   ", ln.strip())
    # owner/search_path
    r = c.execute("select p.proowner::regrole::text, p.prosecdef, p.proconfig from pg_proc p join pg_namespace ns on ns.oid=p.pronamespace where ns.nspname='app' and p.proname=%s",(n,)).fetchone()
    print(f"   owner/def/config: {r}")
c.close()
