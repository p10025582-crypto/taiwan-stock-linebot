import os, json, datetime, time, requests
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams['font.family'] = ['Noto Sans CJK TC','DejaVu Sans']
TOKEN=os.environ.get('LINE_CHANNEL_ACCESS_TOKEN','')
USER_ID='Ud46001f5e704a017899868d2204d59c0'
H={'User-Agent':'Mozilla/5.0','Referer':'https://mis.twse.com.tw/stock/fibest.jsp'}
SESS=requests.Session()
try: SESS.get('https://mis.twse.com.tw/stock/index.jsp',headers=H,timeout=15)
except Exception: pass
ITEMS=[('加權指數','tse_t00.tw',None),('00991A','tse_00991A.tw','00991A'),('00981A','tse_00981A.tw','00981A'),('台積電','tse_2330.tw','2330'),('台達電','tse_2308.tw','2308'),('聯發科','tse_2454.tw','2454'),('大立光','tse_3008.tw','3008'),('欣興','tse_3037.tw','3037'),('華邦電','tse_2344.tw','2344')]

def get_json(url,timeout=20):
    # 證交所偶爾逾時：重試 3 次（間隔 5/10 秒）再放棄
    last=None
    for i in range(3):
        try:
            return requests.get(url,headers=H,timeout=timeout).json()
        except Exception as e:
            last=e
            if i<2: time.sleep(5*(i+1))
    raise last
def prev4(stock):
    if stock is None:
        j=get_json('https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?response=json')
        rows=j['data'][-4:]; v=[float(r[4].replace(',','')) for r in rows]; return sum(v),v[-1]
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    j=get_json(f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?response=json&date={now:%Y%m01}&stockNo={stock}')
    rows=j['data'][-4:]; v=[float(r[6].replace(',','')) for r in rows]; return sum(v),v[-1]
def mis(code):
    for _ in range(3):
        try:
            j=SESS.get(f'https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={code}&json=1&delay=0',headers=H,timeout=15).json()
            d=j['msgArray'][0]; z=d.get('z','-')
            if z in ('-','',None):
                z=d.get('b','-').split('_')[0]
            return float(z)
        except Exception:
            continue
    sym='^TWII' if code=='tse_t00.tw' else code[4:-3]+'.TW'
    j=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=1d',headers=H,timeout=15).json()
    return float(j['chart']['result'][0]['meta']['regularMarketPrice'])
def fmt(v): return f'{v:,.0f}' if v>=100 else f'{v:.2f}'
def is_trading_day():
    # 休市防呆：cron-job 不知道台股休市，假日也會觸發。
    # 以證交所休市行事曆為準（08:00 開盤前也適用）；抓不到退回 MIS 報價日期。
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    if now.weekday()>=5: return False
    try:
        roc=f'{now.year-1911}{now:%m%d}'
        j=get_json('https://openapi.twse.com.tw/v1/holidaySchedule/holidaySchedule',timeout=15)
        for e in j:
            if e.get('Date')==roc and ('放假' in e.get('Description','') or '無交易' in e.get('Description','')):
                return False
        return True
    except Exception:
        pass
    try:
        j=SESS.get('https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch=tse_t00.tw&json=1&delay=0',headers=H,timeout=15).json()
        d=str(j['msgArray'][0].get('d',''))
        if len(d)==8:
            return d==now.strftime('%Y%m%d')
    except Exception:
        pass
    return True
def trigger_main():
    # 08:00 盤前版：與盤中相對位置同一格式，紅點為昨收位置
    if not is_trading_day():
        print('休市日，跳過產圖'); return
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    wd='一二三四五六日'[now.weekday()]
    rows=[]
    for name,code,stock in ITEMS:
        S,last=prev4(stock)
        bias=(last-S/4)/(S/4)*100  # 昨收相對今日0%價的位置
        rows.append((name,last,bias,S*0.23762,S*0.2407,S*0.2594,S*0.26263))
    fig,ax=plt.subplots(figsize=(7.2,10.4),dpi=200)
    ax.set_xlim(0,100); ax.set_ylim(-7,100); ax.axis('off')
    ax.text(2,97,f'乖離觸發價｜{now:%m/%d}（{wd}）{now:%H:%M} 版本',fontsize=15,weight='bold',va='top')
    y=90
    # 加權指數主軸：整列加框區隔
    ax.add_patch(FancyBboxPatch((0.5,y-8.6),99,11.6,boxstyle='round,pad=0,rounding_size=1.2',fc='#eff6ff',ec='#2563eb',lw=1.6,zorder=0))
    for name,p,bias,a,b,c,d in rows:
        ax.text(2,y+0.6,name,fontsize=12,weight='bold',va='center')
        if abs(bias)>=3:
            bx=2+len(name)*3.4+2
            ax.add_patch(FancyBboxPatch((bx,y-0.9),6,3,boxstyle='round,pad=0,rounding_size=1.5',fc='#ef4444',ec='none'))
            cx=bx+3
            ax.plot([cx-0.9,cx-0.7,cx-0.35,cx+0.35,cx+0.7,cx+0.9],[y+0.05,y+0.95,y+1.45,y+1.45,y+0.95,y+0.05],color='white',lw=1.6,solid_capstyle='round')
            ax.plot([cx-1.05,cx+1.05],[y-0.1,y-0.1],color='white',lw=1.6,solid_capstyle='round')
            ax.plot(cx,y-0.45,'o',ms=2.5,mfc='white',mec='white')
        ax.text(98,y+0.6,f'昨收 {fmt(p)}　乖離 {bias:.2f}%',fontsize=11,ha='right',va='center',
                bbox=dict(boxstyle='round,pad=0.3',fc='#f1f5f9',ec='#cbd5e1'))
        by=y-4.2
        for x0,x1,col in [(2,26,'#22c55e'),(26,74,'#eab308'),(74,98,'#ef4444')]:
            ax.add_patch(FancyBboxPatch((x0,by-0.9),x1-x0,1.8,boxstyle='round,pad=0,rounding_size=0.9',fc=col,ec='none'))
        X=lambda v:2+(v+6)/12*96
        ax.plot([50,50],[by-1.3,by+1.3],color='black',lw=1,alpha=.5)
        for v in (-4,4):
            ax.plot([X(v),X(v)],[by-1.6,by+1.6],color='white',lw=4,solid_capstyle='round')
            ax.plot([X(v),X(v)],[by-1.6,by+1.6],color='#334155',lw=1.2)
        bx=max(2,min(98,X(bias)))
        ax.plot(bx,by,'o',ms=13,mfc='#dc2626',mec='white',mew=2.2,zorder=5)
        ax.plot(bx,by,'o',ms=13,mfc='none',mec='#7f1d1d',mew=0.8,zorder=6)
        for v,val in [(-4,a),(-3,b),(3,c),(4,d)]:
            ax.text(X(v),by-3.4,fmt(val),fontsize=9,ha='center',color='#64748b')
        y-=10.8
    os.makedirs('charts',exist_ok=True)
    fig.savefig('charts/bias.png',bbox_inches='tight'); plt.close(fig)
    print(json.dumps(rows,ensure_ascii=False))
def main():
    if not is_trading_day():
        print('休市日，跳過產圖')
        return
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    wd='一二三四五六日'[now.weekday()]
    items=ITEMS
    rows=[]
    for name,code,stock in items:
        S,_last=prev4(stock); p=mis(code)
        bias=(p-(S+p)/5)/((S+p)/5)*100
        rows.append((name,p,bias,S*0.23762,S*0.2407,S*0.2594,S*0.26263))
    fig,ax=plt.subplots(figsize=(7.2,10.4),dpi=200)
    ax.set_xlim(0,100); ax.set_ylim(-7,100); ax.axis('off')
    ax.text(2,97,f'乖離相對位置｜{now:%m/%d}（{wd}）{now:%H:%M} 版本',fontsize=15,weight='bold',va='top')
    y=90
    # 加權指數主軸：整列加框區隔
    ax.add_patch(FancyBboxPatch((0.5,y-8.6),99,11.6,boxstyle='round,pad=0,rounding_size=1.2',fc='#eff6ff',ec='#2563eb',lw=1.6,zorder=0))
    for name,p,bias,a,b,c,d in rows:
        ax.text(2,y+0.6,name,fontsize=12,weight='bold',va='center')
        if abs(bias)>=3:
            # bell icon badge (drawn, no emoji font needed)
            bx=2+len(name)*3.4+2
            ax.add_patch(FancyBboxPatch((bx,y-0.9),6,3,boxstyle='round,pad=0,rounding_size=1.5',fc='#ef4444',ec='none'))
            cx=bx+3
            ax.plot([cx-0.9,cx-0.7,cx-0.35,cx+0.35,cx+0.7,cx+0.9],[y+0.05,y+0.95,y+1.45,y+1.45,y+0.95,y+0.05],color='white',lw=1.6,solid_capstyle='round')
            ax.plot([cx-1.05,cx+1.05],[y-0.1,y-0.1],color='white',lw=1.6,solid_capstyle='round')
            ax.plot(cx,y-0.45,'o',ms=2.5,mfc='white',mec='white')
        ax.text(98,y+0.6,f'現價 {fmt(p)}　乖離 {bias:.2f}%',fontsize=11,ha='right',va='center',
                bbox=dict(boxstyle='round,pad=0.3',fc='#f1f5f9',ec='#cbd5e1'))
        by=y-4.2
        for x0,x1,col in [(2,26,'#22c55e'),(26,74,'#eab308'),(74,98,'#ef4444')]:
            ax.add_patch(FancyBboxPatch((x0,by-0.9),x1-x0,1.8,boxstyle='round,pad=0,rounding_size=0.9',fc=col,ec='none'))
        X=lambda v:2+(v+6)/12*96
        ax.plot([50,50],[by-1.3,by+1.3],color='black',lw=1,alpha=.5)
        for v in (-4,4):
            ax.plot([X(v),X(v)],[by-1.6,by+1.6],color='white',lw=4,solid_capstyle='round')
            ax.plot([X(v),X(v)],[by-1.6,by+1.6],color='#334155',lw=1.2)
        bx=max(2,min(98,X(bias)))
        ax.plot(bx,by,'o',ms=13,mfc='#dc2626',mec='white',mew=2.2,zorder=5)
        ax.plot(bx,by,'o',ms=13,mfc='none',mec='#7f1d1d',mew=0.8,zorder=6)
        for v,val in [(-4,a),(-3,b),(3,c),(4,d)]:
            ax.text(X(v),by-3.4,fmt(val),fontsize=9,ha='center',color='#64748b')
        y-=10.8
    os.makedirs('charts',exist_ok=True)
    fig.savefig('charts/bias.png',bbox_inches='tight'); plt.close(fig)
    print(json.dumps(rows,ensure_ascii=False))
if __name__=='__main__':
    trigger_main() if os.environ.get('MODE')=='trigger' else main()

def push_image(url):
    if not is_trading_day():
        print('休市日，跳過 LINE 推播')
        return
    r=requests.post('https://api.line.me/v2/bot/message/broadcast',
        headers={'Authorization':f'Bearer {TOKEN}','Content-Type':'application/json'},
        json={'messages':[{'type':'image','originalContentUrl':url,'previewImageUrl':url}]},timeout=20)
    print('LINE push',r.status_code,r.text[:200])
