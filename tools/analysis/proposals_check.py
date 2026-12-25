"""10 支企劃的答案與『錯答怎麼來』驗算。用法：python3 proposals_check.py"""
import sympy as sp, math
x=sp.symbols('x')
ok=True
def show(tag, cond, msg):
    global ok
    ok = ok and bool(cond)
    print(f"[{'OK' if cond else 'FAIL'}] {tag}: {msg}")

# 企劃1 (x+1)^2=16
s=sp.solveset(sp.Eq((x+1)**2,16),x,sp.S.Reals)
show('#1 正解', s==sp.FiniteSet(3,-5), f"(x+1)^2=16 的解 {s}")
show('#1 錯答來源', sp.solveset(sp.Eq(x+1,4),x)==sp.FiniteSet(3), "只取 x+1=4 得 x=3")
show('#1 驗算', (-5+1)**2==16 and (3+1)**2==16, "(-5+1)^2=16, (3+1)^2=16")

# 企劃7 配方 x^2+8x=9
s=sp.solveset(sp.Eq(x**2+8*x,9),x)
show('#7 正解', s==sp.FiniteSet(1,-9), f"x^2+8x=9 的解 {s}")
show('#7 配方', sp.expand((x+4)**2)==x**2+8*x+16 and 9+16==25, "(x+4)^2=x^2+8x+16，右邊 9+16=25")
w=sp.solveset(sp.Eq((x+4)**2,9),x)
show('#7 錯答來源', w==sp.FiniteSet(-1,-7), f"右邊沒加 16：(x+4)^2=9 得 {w}")
show('#7 錯答代回不合', all(v**2+8*v!=9 for v in (-1,-7)), f"代回：(-1)->{(-1)**2+8*(-1)}，(-7)->{(-7)**2+8*(-7)}，都不是 9")

# 企劃4 (x+3)(x-2)=0
s=sp.solveset(sp.Eq((x+3)*(x-2),0),x)
show('#4 正解', s==sp.FiniteSet(-3,2), f"(x+3)(x-2)=0 的解 {s}")
show('#4 錯答代回不合', (3+3)*(3-2)==6 and (-2+3)*(-2-2)==-4, "x=3 代回得 6；x=-2 代回得 -4，都不是 0")

# 企劃2 2^10+2^10
show('#2 正解', 2**10+2**10==2**11==2048, f"2^10+2^10={2**10+2**10}=2^11")
show('#2 錯答', 2**20==1048576 and 2**20!=2**10+2**10, f"2^20={2**20}（那是 2^10×2^10）")

# 企劃9 貓是狗的 3 倍
d=2; c=3*d
show('#9 正解', c==3*d, f"狗 {d} 隻→貓 {c} 隻：c=3d 成立")
show('#9 錯答', 3*c!=d, f"3c={3*c} 不等於 d={d}")

# 企劃5 珍奶比紅茶貴 15，1 珍奶+3 紅茶=175
t=sp.solve(sp.Eq((x+15)+3*x,175),x)[0]
show('#5 正解', t==40 and t+15==55 and 55+3*40==175, f"紅茶 {t} 元，珍奶 {t+15} 元，55+120=175")
show('#5 錯答來源', t==40, "40 是 x（紅茶），題目問珍奶")

# 企劃8 內心角：∠A=40°
A=math.radians(40); B=math.radians(75); C=math.pi-A-B
# 座標：B(0,0), C(a,0)
a=1.0; b=a*math.sin(B)/math.sin(A); c_=a*math.sin(C)/math.sin(A)
Bp=(0,0); Cp=(a,0); Ap=(c_*math.cos(B), c_*math.sin(B))
I=((a*Ap[0]+b*Bp[0]+c_*Cp[0])/(a+b+c_), (a*Ap[1]+b*Bp[1]+c_*Cp[1])/(a+b+c_))
def ang(P,Q,R):
    v1=(P[0]-Q[0],P[1]-Q[1]); v2=(R[0]-Q[0],R[1]-Q[1])
    return math.degrees(math.acos((v1[0]*v2[0]+v1[1]*v2[1])/math.hypot(*v1)/math.hypot(*v2)))
bic=ang(Bp,I,Cp)
show('#8 正解', abs(bic-110)<1e-9, f"∠A=40°、∠B=75°、∠C=65° 的座標算出 ∠BIC={bic:.6f}°（公式 90+40/2=110）")
# 換一組 B、C 再驗（結果只跟 ∠A 有關）
B2=math.radians(30); C2=math.pi-A-B2
b2=a*math.sin(B2)/math.sin(A); c2=a*math.sin(C2)/math.sin(A)
A2=(c2*math.cos(B2), c2*math.sin(B2))
I2=((a*A2[0]+c2*a)/(a+b2+c2), (a*A2[1])/(a+b2+c2))
show('#8 不同形狀', abs(ang(Bp,I2,Cp)-110)<1e-9, f"∠B=30° 時 ∠BIC={ang(Bp,I2,Cp):.6f}°")
# 外心角 = 2A = 80（錯答來源）
ox=a/2; oy=(Ap[0]**2+Ap[1]**2-a*Ap[0])/(2*Ap[1])
boc=ang(Bp,(ox,oy),Cp)
show('#8 錯答來源', abs(boc-80)<1e-9, f"外心 O 的 ∠BOC={boc:.6f}°（=2×40）")

# 企劃6 切線段：OP=13, r=5
pt=math.sqrt(13**2-5**2)
show('#6 正解', abs(pt-12)<1e-12, f"PT=√(13²-5²)={pt}")
# 座標驗算：O(0,0)，P(13,0)，切點 T
T=(25/13, 60/13)
show('#6 座標', abs(math.hypot(*T)-5)<1e-12 and abs((T[0])*(T[0]-13)+T[1]*T[1])<1e-12 and abs(math.hypot(T[0]-13,T[1])-12)<1e-12, f"切點 T=(25/13,60/13)：OT=5、OT⊥PT、PT={math.hypot(T[0]-13,T[1])}")
show('#6 錯答來源', 13-5==8, "13-5=8 是 P 到圓上最近點的距離")

# 企劃10 等腰三角形 腰 5 底 6
h=math.sqrt(5**2-3**2)
show('#10 正解', h==4 and 0.5*6*h==12, f"高=√(5²-3²)={h}，面積={0.5*6*h}")
show('#10 座標', abs(math.hypot(3,4)-5)<1e-12, "頂點 (3,4)、底 (0,0)-(6,0)：兩腰都是 5")
show('#10 錯答來源', 0.5*6*5==15, "把腰 5 當高：6×5÷2=15")

# 企劃3 2027^2-2027*2026
show('#3 正解', 2027**2-2027*2026==2027, f"2027²-2027×2026={2027**2-2027*2026}")
show('#3 錯答來源', 2027**2-2026*2028==1, f"長得很像的 2027²-2026×2028={2027**2-2026*2028}（平方差那一型才是 1）")
show('#3 因式', sp.factor(x**2-x*(x-1))==x, "a²-a(a-1)=a")
print('ALL OK' if ok else 'SOMETHING FAILED')
