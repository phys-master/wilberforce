#!/usr/bin/env python3
"""Wilberforce Scope • macOS, Python 3.9+, standard library."""
import collections
import fcntl
import glob
import json
import math
import os
from pathlib import Path
import secrets
import termios
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PAGE = r"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Вильберфорс • Осциллограф</title>
<style>
*{box-sizing:border-box}body{margin:0;padding:2vh 2vw;background:#126e70;font:14px Arial,sans-serif;color:#101419}
main,button,select{background:#c5c7c9;border:2px solid;border-color:white #313436 #313436 white;box-shadow:1px 1px #000}
main{max-width:1240px;margin:auto;padding:5px}header,nav,footer,.line{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{background:linear-gradient(90deg,#000064,#1564a0);padding:7px;color:white;font-weight:bold;font-size:16px}
header span,.value{margin-left:auto}header span,footer,.line,#state{font:14px Menlo,monospace}
nav,footer{padding:10px 6px}button,select{font:inherit;padding:5px 9px;border-radius:0;cursor:pointer;max-width:100%}
button:active,.in{border:2px solid;border-color:#56595d white white #56595d}
#state{padding:7px;background:#e7e7dd;overflow-wrap:anywhere}
#lamp{display:inline-block;width:11px;height:11px;border:1px solid #222;margin-right:9px}
section{background:#081619;margin-top:6px;color:var(--c)}
.line{padding:9px 14px 0;font-weight:bold}.value{font-size:17px}
canvas{display:block;width:100%;height:clamp(180px,29vh,400px)}
footer{font-size:12px;justify-content:space-between}small{display:block;padding:2px 6px 7px;line-height:1.5;font-size:13px}
@media(max-width:680px){header span{display:none}.line{font-size:12px}.value{font-size:14px}nav{gap:7px}}
</style>
<main>
<header><svg width="29" height="19" viewBox="0 0 29 19"><path stroke="#77ffaf" fill="none" stroke-width="2" d="M0 10H6L11 2 17 17 22 10H29"/></svg>Маятник Вильберфорса<span>USB SCOPE &nbsp; 1.1</span></header>
<nav><label for="port">Порт</label><select id="port"></select><button id="link" disabled>Подключить</button>
<label>Окно <select id="span"><option>5</option><option selected>10</option><option>20</option><option>60</option></select> с</label>
<label>ИК <select id="mode"><option>см</option><option>АЦП</option></select></label>
<button id="hold" disabled>Пауза</button></nav>
<div class="in" id="state" role="status"><i id="lamp"></i><span id="msg">Запуск…</span></div>
<section class="in" style="--c:#74fcb4"><div class="line"><span id="title">01 &nbsp; ВЕРТИКАЛЬ</span><span class="value" id="v1"></span></div><canvas id="a"></canvas></section>
<section class="in" style="--c:#ffc362"><div class="line">02 &nbsp; ВРАЩЕНИЕ · Угловая скорость Z, °/с<span class="value" id="v2"></span></div><canvas id="b"></canvas></section>
<footer><span id="stats"></span><span>115200 бод · 8N1</span></footer>
<small>Время от первой строки по часам Nano. Пунктир соединяет измерения с интервалом от 85 мс до 1,5 с. Пропуски и более длинные паузы разрывают линию. Расстояние приблизительное, рабочая зона 10–80 см. Гироскоп показывает скорость, возможен сдвиг нуля.</small>
</main>
<script>
'use strict';
const $=id=>document.getElementById(id);
let data=null, frozen=null, choices='', busy=false;
const fmt=(x,n=1)=>x.toFixed(n).replace('.',',');
function plot(id,points,k,unit,live){
 const c=$(id),w=c.clientWidth,h=c.clientHeight,d=devicePixelRatio||1;
 c.width=w*d;c.height=h*d;
 const g=c.getContext('2d');g.scale(d,d);
 const color=getComputedStyle(c.parentNode).color;
 const span=+$('span').value,end=Math.max(span,points.length?points[points.length-1][0]:0),start=end-span;
 const rows=points.filter(p=>p[0]>=start);
 const valid=v=>Number.isFinite(v)&&(k!==2||(v>=10&&v<=80));
 const ys=rows.map(p=>p[k]).filter(valid);
 let lo=0,hi=k===1?1023:80;
 if(k===2)lo=10;
 if(k===3){hi=ys.length?Math.max(5,...ys.map(Math.abs))*1.1:250;lo=-hi}
 else if(ys.length){
  let l=Math.min(...ys),r=Math.max(...ys),m=(r+l)/2,b=Math.max(k===1?10:1,(r-l)*.65);
  lo=Math.max(lo,m-b);hi=Math.min(hi,m+b)
 }
 const left=64,right=w-16,top=14,bt=h-35;
 const X=t=>left+(t-start)*(right-left)/span,Y=v=>bt-(v-lo)*(bt-top)/(hi-lo);
 function line(x,y,u,v,col){g.strokeStyle=col;g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.stroke()}
 g.font='12px Menlo, monospace';g.fillStyle='#b2caca';g.textAlign='right';
 for(let i=0;i<=4;i++){
  let v=lo+(hi-lo)*i/4,y=Y(v);
  line(left,y,right,y,i===2&&k===3?'#608082':'#264040');
  g.fillText(fmt(v,k===1||hi-lo>=100?0:1),left-8,y+4)
 }
 const step=span/(w<630?5:10);
 for(let i=Math.ceil(start/step);i<=Math.floor(end/step);i++){
  const x=X(i*step);line(x,top,x,bt,'#264040');
  g.textAlign=x>right-30?'right':'center';g.fillText(fmt(i*step,step<1?1:0),x,bt+15)
 }
 line(left,top,left,bt,'#89a4a8');line(left,bt,right,bt,'#89a4a8');
 g.textAlign='center';g.fillText('Время, с',(left+right)/2,h-4);
 g.fillStyle=g.strokeStyle=color;g.lineWidth=1.8;g.beginPath();
 let prev=null;
 const sparse=[];
 for(const p of rows){
  if(!valid(p[k])){prev=null;continue}
  const x=X(p[0]),y=Y(p[k]),dt=prev?p[0]-prev.t:Infinity;
  if(!p[4]&&dt>0&&dt<=.085001)g.lineTo(x,y);
  else {
   if(!p[4]&&dt>.085001&&dt<=1.500001)sparse.push([prev.x,prev.y,x,y]);
   g.moveTo(x,y)
  }
  const size=dt>.085001?4:2;
  g.fillRect(x-size/2,y-size/2,size,size);
  prev={t:p[0],x,y}
 }
 g.stroke();
 if(sparse.length){
  g.save();g.setLineDash([6,4]);g.lineWidth=1.5;
  for(const segment of sparse)line(...segment,color);
  g.restore()
 }
 const v=rows.length?rows[rows.length-1][k]:null;
 let label=valid(v)?fmt(v,k===1?0:1)+' '+unit:v!==null?'Вне диапазона':'Нет данных';
 $(id==='a'?'v1':'v2').textContent=live?label:'—';
 if(!ys.length){g.font='bold 14px Menlo,monospace';g.fillText(rows.length?label:'Нет данных',(left+right)/2,h/2)}
}
function render(){
 const s=frozen||data,raw=$('mode').selectedIndex===1;
 $('title').textContent=raw?'01  ВЕРТИКАЛЬ · АЦП A0, отсчёты':'01  ВЕРТИКАЛЬ · Расстояние, см (оценка)';
 const p=s?s.points:[],live=s&&s.live;
 plot('a',p,raw?1:2,raw?'отсч.':'см',live);plot('b',p,3,'°/с',live);
}
function update(s){
 data=s;
 const list=JSON.stringify([s.ports,s.active?s.port:'']);
 if(choices!==list){
  choices=list;const old=$('port').value,menu=$('port');
  menu.replaceChildren();
  for(const p of s.ports)menu.add(new Option(p,p));
  if(!s.ports.length)menu.add(new Option('Нет USB-портов',''));
  if(s.active)menu.value=s.port;else if(s.ports.includes(old))menu.value=old
 }
 $('port').disabled=s.active;$('link').disabled=busy||(!s.active&&!s.ports.length);
 $('link').textContent=s.active?'Отключить':'Подключить';
 $('lamp').style.background=s.live?'#15b652':s.active?'#fcad20':'#cb3939';
 $('msg').textContent=s.status+(frozen?' • ПАУЗА ЭКРАНА':!s.live&&s.points.length?' • На экране история':'');
 $('hold').disabled=!s.points.length&&!frozen;
 $('hold').textContent=frozen?'Продолжить':'Пауза';
 const p=s.points,n=p.length;
 let dt=n>1?Math.round(1000*(p[n-1][0]-p[n-2][0])):'—';
 $('stats').textContent='Δt '+dt+' мс   |   Пауз >85 мс: '+s.gaps+'   |   Ошибок CSV: '+s.bad+'   |   Сбросов: '+s.resets;
 if(!frozen)render()
}
$('hold').onclick=()=>{frozen=frozen?null:data;update(data)};
$('mode').onchange=$('span').onchange=window.onresize=render;
function offline(){
 $('msg').textContent='Нет связи с Python • Проверьте Терминал';
 $('lamp').style.background='red';$('link').disabled=$('hold').disabled=true;
 data=frozen=null;render()
}
$('link').onclick=async()=>{
 busy=true;$('link').disabled=true;frozen=null;
 try{const r=await fetch('port',{method:'POST',body:data.active?'':$('port').value});if(!r.ok)offline()}
 catch(e){offline()}finally{busy=false}
};
async function tick(){
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),2500);
 try{const r=await fetch('state',{signal:ctrl.signal});update(await r.json())}
 catch(e){offline()}
 clearTimeout(timer);setTimeout(tick,100)
}
tick()
</script></html>
""".encode("utf-8")
TOKEN = "/" + secrets.token_hex(16)


def ports():
    return sorted(p for p in glob.glob("/dev/cu.*")
                  if not p.startswith(("/dev/cu.Bluetooth", "/dev/cu.debug-console")))


def number(s):
    try:
        x = float(s)
        return x if math.isfinite(x) else None
    except ValueError:
        return None


class Monitor:
    def __init__(self):
        self.fd = None
        self.port = ""
        self.status = "Нет связи"
        self.reset()

    def reset(self):
        self.points = collections.deque(maxlen=5000)
        self.last = self.ms = None
        self.elapsed = self.bad = self.gaps = self.resets = 0
        self.buf = b""
        self.skip = False
        self.broken = False

    def close(self, reason="Отключено"):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        self.fd = None
        self.status = reason

    def connect(self, port):
        if port not in ports():
            self.status = "Порт не найден"
            return
        self.close()
        self.reset()
        self.port = port
        try:
            self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            fcntl.ioctl(self.fd, termios.TIOCEXCL)
            a = termios.tcgetattr(self.fd)
            a[:6] = [0, 0, termios.CS8 | termios.CREAD | termios.CLOCAL,
                     0, termios.B115200, termios.B115200]
            a[6][termios.VMIN] = 1
            a[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            termios.tcflush(self.fd, termios.TCIFLUSH)
            self.status = "Порт открыт"
        except (OSError, termios.error) as e:
            self.close("Ошибка порта • " + str(e))

    def poll(self):
        if self.fd is None:
            return
        try:
            if not os.path.exists(self.port):
                self.close("USB отключён")
                return
            for _ in range(8):
                data = os.read(self.fd, 4096)
                if not data:
                    self.close("Связь потеряна")
                    return
                self.feed(data)
        except BlockingIOError:
            pass
        except OSError as e:
            self.close("Обрыв связи • " + str(e))

    def feed(self, data):
        *lines, self.buf = (self.buf + data).split(b'\n')
        for line in lines:
            if self.skip:
                self.skip = False
                continue
            if not line.strip() or line.strip().startswith(b'ms,'):
                continue
            try:
                if len(line) > 200:
                    raise ValueError
                stamp, raw, ir, gyro = line.decode("ascii").strip().split(',')
                ms = int(stamp)
                if not 0 <= ms < 2**32:
                    raise ValueError
            except ValueError:
                self.bad += 1
                self.broken = True
                continue
            adc, cm, z = map(number, (raw, ir, gyro))
            if adc is not None and (not adc.is_integer() or not 0 <= adc <= 1023):
                adc = None
            if self.ms is not None:
                dt = (ms - self.ms) % 2**32
                if not dt:
                    self.bad += 1
                    continue
                if ms < self.ms and dt > 60000:
                    self.resets += 1
                    self.points.clear()
                    self.elapsed = 0
                else:
                    self.elapsed += dt
                    if dt > 85:
                        self.gaps += 1
            self.ms = ms
            self.last = time.monotonic()
            self.points.append([self.elapsed / 1000, adc, cm, z, self.broken])
            self.broken = False
            while self.points[0][0] < self.elapsed / 1000 - 61:
                self.points.popleft()
        if len(self.buf) > 200:
            self.buf = b""
            self.skip = self.broken = True
            self.bad += 1

    def state(self):
        age = None if self.last is None else time.monotonic() - self.last
        active = self.fd is not None
        live = active and age is not None and age < 1.5
        status = self.status
        if active:
            status = "Приём CSV" if live else ("Ожидание CSV" if age is None else "Нет свежих данных")
        return dict(points=list(self.points), status=status, live=live, active=active,
                    port=self.port, ports=ports(), bad=self.bad, gaps=self.gaps,
                    resets=self.resets, age=age)


monitor = Monitor()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def do_GET(self):
        if self.path == TOKEN + "/":
            self.reply(PAGE, "text/html")
        elif self.path == TOKEN + "/state":
            monitor.poll()
            self.reply(json.dumps(monitor.state(), allow_nan=False).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != TOKEN + "/port" or self.headers.get('Origin') != origin:
            self.send_error(403)
            return
        n = int(self.headers.get("Content-Length", "0"))
        if not 0 <= n <= 512:
            self.send_error(400)
            return
        port = self.rfile.read(n).decode("utf8", "replace")
        if port and monitor.fd is None:
            monitor.connect(port)
        elif not port:
            monitor.close()
        self.reply(b"{}")


class Server(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(0.4)
        return sock, addr

    def service_actions(self):
        monitor.poll()


if __name__ == "__main__":
    with Server(("127.0.0.1", 0), Handler) as server:
        origin = "http://127.0.0.1:" + str(server.server_port)
        url = origin + TOKEN + "/"
        print("Откройте", url, "\nДля выхода нажмите Ctrl+C", flush=True)
        try:
            if ports() == ["/dev/cu.usbserial-10"]:
                monitor.connect("/dev/cu.usbserial-10")
            webbrowser.open(url)
            server.serve_forever(0.025)
        except KeyboardInterrupt:
            pass
        finally:
            monitor.close()
