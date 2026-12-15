import re, sys, time, requests
B = "http://172.28.0.10:8080"
s = requests.Session()
r = s.post(B + "/login", data={"username": "openplc", "password": "openplc"})
print("login", r.status_code, "Dashboard" in r.text)
cmd = sys.argv[1]
if cmd == "list":
    t = s.get(B + "/modbus").text
    i = t.find("<table")
    print(re.sub(r"\s+", " ", t[i:t.find("</table>", i)]))
    t = s.get(B + "/dashboard").text
    i = t.find("Status:")
    print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[i - 600:i + 600])))
elif cmd == "show":
    t = s.get(B + "/modbus-edit-device?table_id=" + sys.argv[2]).text
    for m in re.finditer(r"getElementById\('(\w+)'\)\.value = ['\"]?([^'\";]*)", t):
        print(m.group(1), "=", m.group(2))
elif cmd == "delete":
    print(s.get(B + "/delete-device?dev_id=" + sys.argv[2]).status_code)
elif cmd == "add":
    d = dict(device_name="EB01_campo", device_protocol="TCP", device_id="1", device_ip="172.28.0.30",
             device_port="5020", device_cport="", device_baud="115200", device_parity="None",
             device_data="8", device_stop="1",
             di_start="0", di_size="0", do_start="0", do_size="2", ai_start="0", ai_size="0",
             aor_start="0", aor_size="4", aow_start="0", aow_size="0")
    r = s.post(B + "/add-modbus-device", data=d)
    print(r.status_code, r.url)
    if "--form" in sys.argv:
        t = s.get(B + "/add-modbus-device").text
        print(sorted(set(re.findall(r"name=['\"](\w+)['\"]", t))))
        print(re.findall(r"<option[^>]*value=['\"]([^'\"]*)['\"]", t)[:20])
elif cmd == "upload":
    with open(sys.argv[2], "rb") as f:
        t = s.post(B + "/upload-program", files={"file": ("bombeo.st", f)}).text
    pf = re.search(r"prog_file['\"][^>]*value=['\"]([^'\"]+)", t) or re.search(r"value=['\"]([^'\"]+\.st)['\"]", t)
    print("prog_file", pf and pf.group(1))
    if not pf:
        i = t.find("<form")
        print(re.sub(r"\s+", " ", t[i:i + 2500]))
        sys.exit()
    r = s.post(B + "/upload-program-action", data={"prog_name": "EB01 bombeo", "prog_descr": "PF nivel 1: proteccion de la bomba B-101",
                                                   "prog_file": pf.group(1), "epoch_time": str(int(time.time()))})
    print("action", r.status_code, r.url)
    r = s.get(B + "/compile-program?file=" + pf.group(1))
    print("compile", r.status_code)
    for _ in range(90):
        time.sleep(2)
        lg = s.get(B + "/compilation-logs").text
        if "Compilation finished" in lg or "Error" in lg or "error" in lg:
            break
    print(lg[-1500:])
elif cmd in ("start", "stop"):
    print(s.get(B + ("/start_plc" if cmd == "start" else "/stop_plc")).status_code)
elif cmd == "settings":
    t = s.get(B + "/settings").text
    print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:1500])
