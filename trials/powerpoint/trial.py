"""Vẽ slide một lần bằng Arimo, đo bằng Chromium, ghi PowerPoint bằng Arial.

Chạy: python trial.py <thư mục prototype cũ> <thư mục ra, có sẵn Arimo.ttf, Math.otf, tone.mp3>
Hàm dựng hiệu ứng mượn từ bản mẫu cũ; code thật phải viết lại trong core.
"""
import sys,asyncio,io,base64,os
sys.path.insert(0,sys.argv[1]); os.chdir(sys.argv[2])
b64=lambda f:base64.b64encode(open(f,'rb').read()).decode()
FACE=f'@font-face{{font-family:Arimo;src:url(data:font/ttf;base64,{b64("Arimo.ttf")});font-weight:400 700}}@font-face{{font-family:CoreMath;src:url(data:font/otf;base64,{b64("Math.otf")})}}'
from slides.pptx import _build_timing,_insert_timing
from playwright.async_api import async_playwright
from pptx import Presentation
from pptx.util import Emu,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.oxml.ns import qn
import itertools
from fontTools.ttLib import TTFont
HAVE=set(TTFont('Arimo.ttf').getBestCmap()); MATH=set(TTFont('Math.otf').getBestCmap())
PX=6350
CSS='''*{box-sizing:border-box;margin:0}body{width:1920px;height:1080px;font-family:Arimo,CoreMath;position:relative;background:#FFFDF7;padding:80px;color:#1F2937}
h1{font-size:64px;margin-bottom:50px}.card{background:#DBEAFE;border:3px solid #2563EB;border-radius:24px;padding:28px 36px}
.row{display:flex;justify-content:space-between;align-items:center;margin-bottom:36px}.w{width:560px;font-size:44px}.bub{max-width:1000px;margin-bottom:34px;font-size:44px;line-height:1.3}.r{margin-left:auto;background:#FEF3C7;border-color:#D97706}
.raw{width:300px;height:220px}.fill{font-size:52px;line-height:1.6;display:flex;gap:18px;margin-bottom:30px;align-items:center}.blank{background:#F3F4F6;border:3px solid #9CA3AF;border-radius:12px;padding:0 24px}.sym{display:grid;grid-template-columns:repeat(3,1fr);gap:26px}.sym .card{font-size:44px;padding:20px 30px}.para{font-size:40px;line-height:1.4;width:1500px;margin-bottom:36px}.ans{color:#DC2626;font-weight:bold}.snd{width:110px;height:110px;background:#2563EB;border-radius:55px}svg.l{position:absolute;inset:0;width:1920px;height:1080px}'''
t=lambda s,k='',st=0:f'<div data-k="text" data-step="{st}" class="{k}">{s}</div>'
c=lambda s,k='',st=0:f'<div data-k="shape" data-step="{st}" class="card {k}">{t(s,"",st)}</div>'
S1='<h1 data-k="text">Nối câu với câu đáp đúng</h1>'+''.join(f'<div class="row">{c(a,"w")}{c(b,"w")}</div>' for a,b in [("1. Hi. I’m Mai.","a. Fine, thank you."),("2. Goodbye, Mai.","b. Hello, Mai. I’m Ben."),("3. How are you, Mai?","c. Bye, Ben.")])+'<svg class="l">'+''.join(f'<line data-k="line" data-step="{i+1}" x1="640" y1="{y1}" x2="1280" y2="{y2}" stroke="#DC2626" stroke-width="8"/>' for i,(y1,y2) in enumerate([(252,401),(401,550),(550,252)]))+'</svg>'
S2='<h1 data-k="text">Nghe và nhắc lại</h1>'+c("Ben: Hello. I’m Ben.","bub",0)+c("Mai: Hi, Ben. I’m Mai. Đây là một lượt thoại cố ý viết dài để chữ phải xuống dòng, xem PowerPoint có ngắt dòng giống trình duyệt không.","bub r",1)+c("Ben: How are you, Mai?","bub",2)+'<canvas data-k="raster" data-step="0" class="raw"></canvas><script>const x=document.querySelector("canvas");x.width=300;x.height=220;const g=x.getContext("2d");g.fillStyle="#34D399";g.fillRect(0,0,300,220);g.fillStyle="#fff";g.beginPath();g.arc(150,110,70,0,7);g.fill()</script>'
S3='<h1 data-k="text">Nghe rồi điền từ</h1><div data-k="sound" class="snd" style="margin-bottom:40px"></div>'+''.join(f'<div class="fill">{t(a)}<div data-k="shape" data-step="0" class="blank">{t(b,"ans",i+1)}</div>{t(d)}</div>' for i,(a,b,d) in enumerate([("1.","Hello",". I’m Ben."),("2. Hi, Ben.","I’m","Mai."),("3.","Goodbye",", Lucy.")]))
S4='<h1 data-k="text">Ký hiệu: so với ảnh đi kèm</h1><div class="sym">'+''.join(c(q) for q in ["a ≤ b ≥ c ≠ d","x ∈ A, y ∉ B","A ∩ B ∪ C","A ⊂ B ⊆ C","p ⇒ q ⇔ r","x → ∞","√2 ≈ 1,414","∑ ∫ ∂ ∆","α β π θ Ω","∠ABC = 90°","a ⊥ b ∥ c","∀x ∃y ∅ ℝ ℕ","½ ¾ x² x³","/θɪŋk/ /ʃiː/ ˈ ː","± × ÷ · …"])+'</div>'
S5='<h1 data-k="text">Xuống dòng và chữ đậm</h1>'+''.join(f'<div data-k="text" data-step="{i}" class="para" style="font-weight:{w}">{q}</div>' for i,(w,q) in enumerate([(400,"Nghiêng, ngưỡng, khuỷu tay, quyển truyện: đoạn này dài để kiểm tra chỗ ngắt dòng của tiếng Việt có dấu trong PowerPoint so với trình duyệt."),(700,"Đoạn chữ đậm cũng phải ngắt dòng đúng chỗ, vì bề rộng chữ đậm khác chữ thường và dễ lệch nhất khi đổi phông."),(400,"Hello, my name is Mai. I am eight years old. What is your name? How old are you? Nice to meet you, too!")]))
JS='''()=>[...document.querySelectorAll("[data-k]")].map((e,i)=>{const k=e.dataset.k,s=getComputedStyle(e),o={k,step:+(e.dataset.step||0),i};e.dataset.i=i;
if(k=="line"){for(const a of ["x1","y1","x2","y2"])o[a]=+e.getAttribute(a);o.color=e.getAttribute("stroke");o.w=+e.getAttribute("stroke-width");return o}
const r=e.getBoundingClientRect();Object.assign(o,{x:r.x,y:r.y,w:r.width,h:r.height,bg:s.backgroundColor,bc:s.borderColor,bw:parseFloat(s.borderWidth),rad:parseFloat(s.borderRadius),color:s.color,fs:parseFloat(s.fontSize),b:+s.fontWeight>=600,lh:parseFloat(s.lineHeight)||0});
if(k=="text"){const n=document.createRange();n.selectNodeContents(e);const nr=n.getBoundingClientRect(),pr=e.parentElement.getBoundingClientRect(),pc=getComputedStyle(e.parentElement);const room=Math.min(r.width,pr.width-parseFloat(pc.paddingLeft)-parseFloat(pc.paddingRight));o.over=nr.width>room+1||nr.height>r.height*1.15;const ys=new Set([...n.getClientRects()].map(q=>Math.round(q.y)));o.lines=ys.size;o.text=e.textContent;
 /* ngat dong that */let L=[],cur="",py=null;const w=document.createTreeWalker(e,4);let nd;while(nd=w.nextNode()){for(let j=0;j<nd.length;j++){n.setStart(nd,j);n.setEnd(nd,j+1);const q=n.getBoundingClientRect();if(q.width&&py!==null&&q.y>py+5){L.push(cur);cur=""}if(q.width)py=q.y;cur+=nd.data[j]}}L.push(cur);o.L=L}return o})'''
import re
def rgb(s):
    v=[float(q) for q in re.findall(r'[\d.]+',s)] if s.startswith('rgb') else [int(s[i:i+2],16) for i in (1,3,5)]
    return None if len(v)==4 and v[3]==0 else RGBColor(*map(int,v[:3]))
async def main():
    prs=Presentation(); prs.slide_width=Emu(1920*PX); prs.slide_height=Emu(1080*PX)
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1920,'height':1080})
        for n,h in enumerate([S1,S2,S3,S4,S5],1):
            await pg.set_content(f'<style>{FACE}{CSS}</style><body>{h}</body>'); await pg.evaluate('document.fonts.ready'); els=await pg.evaluate(JS); await pg.screenshot(path=f'web{n}.png')
            s=prs.slides.add_slide(prs.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor(255,253,247); steps={}
            for e in els:
                E=lambda v:Emu(round(v*PX)); tag='sp'
                if e['k']=='line':
                    sh=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,E(e['x1']),E(e['y1']),E(e['x2']),E(e['y2'])); sh.line.color.rgb=rgb(e['color']); sh.line.width=E(e['w']); tag='cxnSp'
                elif e['k']=='shape':
                    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,E(e['x']),E(e['y']),E(e['w']),E(e['h'])); sh.adjustments[0]=min(.5,e['rad']/min(e['w'],e['h'])); sh.fill.solid(); sh.fill.fore_color.rgb=rgb(e['bg']); sh.line.color.rgb=rgb(e['bc']); sh.line.width=E(e['bw']); sh.shadow.inherit=False
                elif e['k']=='text':
                    # Một dòng thì nới ô để không bị ngắt giữa từ; nhiều dòng thì giữ đúng bề rộng đo
                    one=len(e['L'])==1; sh=s.shapes.add_textbox(E(e['x']),E(e['y']),E(e['w']*1.05+12 if one else e['w']),E(e['h'])); f=sh.text_frame; f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0; f.word_wrap=not one; f.vertical_anchor=MSO_ANCHOR.MIDDLE
                    
                    for math,part in itertools.groupby(e['text'],lambda ch:ord(ch) not in HAVE):
                        r=f.paragraphs[0].add_run(); r.text=''.join(part); r.font.size=Pt(e['fs']/2); r.font.bold=e['b']; r.font.name='Cambria Math' if math else 'Arial'; r.font.color.rgb=rgb(e['color'])
                    if e['lh'] and not one: f.paragraphs[0].line_spacing=Pt(e['lh']/2)
                elif e['k']=='raster':
                    png=await pg.locator(f'[data-i="{e["i"]}"]').screenshot(); sh=s.shapes.add_picture(io.BytesIO(png),E(e['x']),E(e['y']),E(e['w']),E(e['h'])); tag='pic'
                elif e['k']=='sound':
                    png=await pg.locator(f'[data-i="{e["i"]}"]').screenshot(); sh=s.shapes.add_movie('tone.mp3',E(e['x']),E(e['y']),E(e['w']),E(e['h']),poster_frame_image=io.BytesIO(png),mime_type='audio/mpeg'); tag='pic'
                for q in sh._element.iter(qn('a:effectRef')): q.set('idx','0')  # bỏ bóng đổ mặc định
                if e['step']: steps.setdefault(e['step'],[]).append((sh.shape_id,tag,tag=='cxnSp'))
            old=s._element.find(qn('p:timing')); media=[v for v in old.iter(qn('p:video'))] if old is not None else []
            tm=_build_timing(sorted(steps.items()))
            if tm is not None:
                root=tm.find('.//'+qn('p:childTnLst')); top=max(int(q.get('id')) for q in tm.iter(qn('p:cTn')))
                for v in media:
                    for q in v.iter(qn('p:cTn')): top+=1; q.set('id',str(top))
                    root.append(v)
                _insert_timing(s._element,tm)
            print('tràn:',[e['text'] for e in els if e.get('over')],end=' '); print(n,len(els),'phần tử; số bước',len(steps),'; dòng chữ',[len(e['L']) for e in els if e['k']=='text'])
        await b.close()
    al=''.join(re.sub('<[^>]*>','',q) for q in [S1,S3,S4,S5]); miss=sorted({x for x in al if ord(x) not in HAVE}); print('không có trong Arimo:',''.join(miss),'| không phông nào có:',''.join(x for x in miss if ord(x) not in MATH))
    prs.save('thu-powerpoint.pptx')
asyncio.run(main())
