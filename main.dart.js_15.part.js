((a,b)=>{a[b]=a[b]||{}})(self,"$__dart_deferred_initializers__")
$__dart_deferred_initializers__.current=function(a,b,c,$){var J,B,C,K,I,M,A={Ft:function Ft(d,e,f,g,h,i,j){var _=this
_.B=null
_.p=d
_.ah=e
_.bM=f
_.a6=_.bD=null
_.dH=g
_.p$=h
_.dy=i
_.b=_.fy=null
_.c=0
_.y=_.d=null
_.z=!0
_.Q=null
_.as=!1
_.at=null
_.ay=$
_.ch=j
_.CW=!1
_.cx=$
_.cy=!0
_.db=!1
_.dx=$},ald:function ald(d){this.a=d},PG:function PG(d,e,f,g){var _=this
_.e=d
_.f=e
_.c=f
_.a=g},
aWr(d){var x=y.C
x=B.v(new B.z(D.PC,new A.aJ8(d),x),x.h("X.E"))
x.$flags=1
return x},
aJ8:function aJ8(d){this.a=d},
b6K(d){var x,w,v,u=y.g.a(d.i(0,"profiles"))
if(u==null)u=C.T
x=J.d8(u,y.f)
x=B.cz(x,new A.aqK(),x.$ti.h("p.E"),y.U)
w=B.v(x,B.l(x).h("p.E"))
x=d.i(0,"dataset")
if(x!=null)J.T(x)
x=d.i(0,"generated_at_utc")
if(x!=null)J.T(x)
x=d.i(0,"source_mode")
if(x!=null)J.T(x)
x=d.i(0,"latest_snapshot_date")
x=x==null?null:J.T(x)
v=d.i(0,"previous_snapshot_date")
v=v==null?null:J.T(v)
A.a40(d.i(0,"profile_count"),w.length)
return new A.mm(x,v,w)},
b6J(d){var x,w,v,u,t,s,r,q,p,o,n,m=y.g.a(d.i(0,"source_history"))
if(m==null)m=C.T
x=d.i(0,"slug")
x=x==null?null:J.T(x)
if(x==null)x=""
w=d.i(0,"display_name")
w=w==null?null:J.T(w)
if(w==null)w=""
v=A.vH(d.i(0,"trend_score_actual"))
A.a4b(d.i(0,"trend_score_prev"))
u=A.a4b(d.i(0,"delta_score"))
t=A.a40(d.i(0,"ranking_actual"),0)
A.a4c(d.i(0,"ranking_prev"))
s=A.a4c(d.i(0,"delta_ranking"))
A.aO5(d.i(0,"sources_present"))
r=y.Y
q=A.aMY(r.a(d.i(0,"github_summary")),"GitHub","github")
p=A.aMY(r.a(d.i(0,"stackoverflow_summary")),"StackOverflow","stackoverflow")
o=A.aMY(r.a(d.i(0,"reddit_summary")),"Reddit","reddit")
n=J.d8(m,y.f)
n=B.cz(n,new A.aqJ(),n.$ti.h("p.E"),y.H)
n=B.v(n,B.l(n).h("p.E"))
r=r.a(d.i(0,"summary_insights"))
return new A.yO(x,w,v,u,t,s,q,p,o,n,A.b6L(r==null?null:r.bh(0,y.N,y.z)))},
aMY(d,e,f){var x
if(d==null)return new A.Ug(e,!1,0,null,null)
x=d.i(0,"source")
if(x!=null)J.T(x)
x=d.i(0,"display_name")
x=x==null?null:J.T(x)
if(x==null)x=e
return new A.Ug(x,J.d(d.i(0,"available"),!0),A.vH(d.i(0,"score_actual")),A.a4b(d.i(0,"score_prev")),A.a4b(d.i(0,"delta_score")))},
b6L(d){var x,w,v,u,t=null
if(d==null)return new A.Uh(t,D.CQ,D.CR)
x=y.Y
w=x.a(d.i(0,"dominant_source"))
v=w==null?t:w.bh(0,y.N,y.z)
if(v==null)w=t
else{w=v.i(0,"source")
if(w!=null)J.T(w)
w=v.i(0,"display_name")
if(w!=null)J.T(w)
A.vH(v.i(0,"score"))
w=v.i(0,"label")
w=w==null?t:J.T(w)
w=new A.aqI(w==null?"":w)}u=x.a(d.i(0,"coverage"))
u=A.b6H(u==null?t:u.bh(0,y.N,y.z))
x=x.a(d.i(0,"momentum"))
return new A.Uh(w,u,A.b6I(x==null?t:x.bh(0,y.N,y.z)))},
b6H(d){var x
if(d==null)return D.CQ
A.a40(d.i(0,"source_count"),0)
A.aO5(d.i(0,"sources_present"))
x=d.i(0,"label")
x=x==null?null:J.T(x)
return new A.Ue(x==null?"":x)},
b6I(d){var x
if(d==null)return D.CR
A.a40(d.i(0,"ranking_actual"),0)
A.a4c(d.i(0,"ranking_prev"))
A.a4c(d.i(0,"delta_ranking"))
A.vH(d.i(0,"score_actual"))
A.a4b(d.i(0,"score_prev"))
x=d.i(0,"label")
x=x==null?null:J.T(x)
return new A.Uf(x==null?"":x)},
a40(d,e){var x
if(B.eJ(d))return d
x=d==null?null:J.T(d)
x=B.bW(x==null?"":x,null)
return x==null?e:x},
vH(d){var x
if(typeof d=="number")return d
if(B.eJ(d))return d
x=d==null?null:J.T(d)
x=B.e4(x==null?"":x)
return x==null?0:x},
a4b(d){var x=d==null?null:J.T(d)
return B.e4(x==null?"":x)},
a4c(d){var x=d==null?null:J.T(d)
return B.bW(x==null?"":x,null)},
aO5(d){var x
if(y.j.b(d)){x=J.dg(d,new A.aIU(),y.N)
x=B.v(x,x.$ti.h("X.E"))
return x}return C.c5},
mm:function mm(d,e,f){this.d=d
this.e=e
this.r=f},
aqK:function aqK(){},
yO:function yO(d,e,f,g,h,i,j,k,l,m,n){var _=this
_.a=d
_.b=e
_.c=f
_.e=g
_.f=h
_.w=i
_.y=j
_.z=k
_.Q=l
_.as=m
_.at=n},
aqJ:function aqJ(){},
Ug:function Ug(d,e,f,g,h){var _=this
_.b=d
_.c=e
_.d=f
_.e=g
_.f=h},
k4:function k4(d,e,f,g){var _=this
_.a=d
_.c=e
_.d=f
_.e=g},
Uh:function Uh(d,e,f){this.a=d
this.b=e
this.c=f},
aqI:function aqI(d){this.d=d},
Ue:function Ue(d){this.c=d},
Uf:function Uf(d){this.f=d},
aIU:function aIU(){},
aKw:function aKw(){},
aKv:function aKv(){},
qz:function qz(d){this.a=d},
b7t(d){return new A.v8(d,null)},
aN9(d,e){return new B.cy(d,B.D(d).h("cy<1>")).gdq().dV(0,new A.as5(e),y.D).c_(0)},
b7C(d,e){var x,w,v,u,t
if(d==null||e.length===0)return null
for(x=d.r,w=x.length,v=0;u=x.length,v<u;x.length===w||(0,B.A)(x),++v){t=x[v]
if(B.AO(t.a)===e)return t}for(v=0;v<x.length;x.length===u||(0,B.A)(x),++v){t=x[v]
if(B.AO(t.b)===e)return t}return null},
aTY(d){var x=B.kw(d==null?"":d)
if(x==null)return""
return C.b.eI(C.e.k(B.nV(x)),2,"0")+"/"+C.b.eI(C.e.k(B.jY(x)),2,"0")+"/"+B.f8(x)},
b7u(d,e){if(d.length===0||e.length===0)return""
return"Comparado (UTC): "+d+" -> "+e},
b7y(d){var x=B.kw(d)
if(x==null)return d
return C.b.eI(C.e.k(B.nV(x)),2,"0")+"/"+C.b.eI(C.e.k(B.jY(x)),2,"0")},
Hp(d){if(d==null)return"-"
return C.d.K(d,2)},
asv(d){var x
if(d==null)return"-"
x=d>0?"+":""
return x+C.d.K(d,2)},
arX(d,e){var x
if(d==null)return"Sin hist\xf3rico previo"
x=e.length!==0?" "+e:""
return A.asv(d)+x+" vs corrida previa"},
b7x(d){if(d==null)return"Sin hist\xf3rico previo"
if(d===0)return"Tendencia estable"
if(d>0)return"Sube "+Math.abs(d)+" posiciones"
return"Baja "+Math.abs(d)+" posiciones"},
b7w(d){if(d==null)return C.aj
if(d>0)return D.l7
if(d<0)return C.bp
return C.d2},
b7B(d){if(d==null)return C.aj
if(d>0)return D.l7
if(d<0)return C.bp
return C.d2},
aTZ(d){var x,w
if(!C.b.l(d,"\xc3")&&!C.b.l(d,"\xc2"))return d
try{x=C.a4.fU(C.MY.c9(d))
return x}catch(w){return d}},
aNc(d){var x,w,v=C.b.au(A.aTZ(d))
if(v.length===0)return v
x=C.b.ht(v,B.bb("[.!?]",!0,!1,!1))
w=x>0&&x<120?C.b.a5(v,0,x+1):v
return w.length>120?C.b.wS(C.b.a5(w,0,117))+"...":w},
b7z(d){var x,w=C.b.au(A.aTZ(d))
if(w.length===0)return w
x=w.toLowerCase()
if(C.b.l(x,"gana 0")||C.b.l(x,"gana 0.0")||C.b.l(x,"mantiene"))return"Mantiene su posici\xf3n frente a la corrida previa."
return w},
aNd(d,e){var x
if(!d.c)return"Fuente no disponible en esta corrida."
x=d.f
if(x==null||e.length===0)return"Sin hist\xf3rico previo para comparar."
if(x===0)return"Se mantiene estable vs la corrida anterior."
if(x>0)return"Aporta crecimiento frente a la corrida anterior."
return"Pierde tracci\xf3n frente a la corrida anterior."},
aNb(d){return new B.cy(d,B.D(d).h("cy<1>")).gdq().dV(0,new A.asc(),y.D).c_(0)},
aTX(d){var x,w,v=C.b.au(d),u=v.length
if(u===0)return"Tecnolog\xeda"
x=B.AO(v)
if(x==="ai-ml")return"AI/ML"
if(x==="c-sharp")return"C#"
if(x==="c-plus-plus")return"C++"
w=v.toLowerCase()
if(w==="javascript")return"JavaScript"
if(w==="typescript")return"TypeScript"
if(C.b.l(v,"-"))return new B.dB(new B.a_(B.b(v.split("-"),y.s),new A.ast(),y.A),new A.asu(),y.X).aZ(0," ")
if(u===1)return v.toUpperCase()
return v[0].toUpperCase()+C.b.bl(v,1)},
b7v(b1,b2,b3,b4,b5,b6){var x,w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f,e,d,a0,a1,a2,a3=null,a4=A.a4q(b5),a5=b1==null?a3:b1.b,a6=b4==null?a3:b4.b,a7=b3==null,a8=a7?a3:b3.b,a9=b6==null?a3:b6.b,b0=a5==null
if(b0)x=a3
else{w=a5.a
w=new B.a_(w,new A.asd(a4),B.D(w).h("a_<1>")).cZ(0,0,new A.ase())
x=w}if(x==null)x=0
v=b0?a3:C.c.cZ(a5.a,0,new A.asf())
if(v==null)v=0
u=x>0?x:v
t=(b0?a3:a5.a.length!==0)===!0?C.c.gP(a5.a).a:"-"
s=b0?a3:C.c.cZ(a5.c,0,new A.ask())
if(s==null)s=0
b0=a6==null
if(b0)r=a3
else{w=a6.a
w=new B.a_(w,new A.asl(a4),B.D(w).h("a_<1>")).cZ(0,0,new A.asm())
r=w}if(r==null)r=0
q=b0?a3:C.c.cZ(a6.a,0,new A.asn())
if(q==null)q=0
p=r>0?r:q
if(!b0&&a6.b.length!==0){w=a6.b
o=new B.z(w,new A.aso(),B.D(w).h("z<1,m>")).c4(0,new A.asp())/w.length}else o=0
n=(b0?a3:a6.a.length!==0)===!0?C.c.gP(a6.a).a:"-"
b0=a8==null
w=!b0
m=!0
if(w)if((a7?a3:b3.a===C.el)!==!0){l=(a7?a3:b3.a===C.bi)===!0
m=l}k=a3
if(w)for(a7=a8.c,l=a7.length,j=0;j<a7.length;a7.length===l||(0,B.A)(a7),++j){i=a7[j]
if(A.a4q(i.a)===a4){k=i
break}}h=(b0?a3:a8.b.length!==0)===!0?C.c.gP(a8.b).b:0
if(w&&a8.a.length!==0){a7=a8.a
g=new B.z(a7,new A.asq(),B.D(a7).h("z<1,m>")).c4(0,new A.asr())/a7.length}else g=0
f=(b0?a3:a8.b.length!==0)===!0?C.c.gP(a8.b).a:"-"
a7=a9==null
if(a7)e=a3
else{b0=a9.c
w=B.D(b0)
l=w.h("dB<1,m>")
l=B.kt(new B.dB(new B.a_(b0,new A.asg(a4),w.h("a_<1>")),new A.ash(),l),l.h("p.E"),y.y).vT(0,new A.asi(),new A.asj())
e=l}if(e==null)e=(a7?a3:a9.c.length!==0)===!0?C.c.gP(a9.c).d:0
d=A.b7A(u,p,m?0:h)
a7=B.b([new A.l6("Dominio en actividad t\xe9cnica","GitHub "+A.z1(u)+", StackOverflow "+A.z1(p)+"."),new A.l6("Calidad de discusi\xf3n","Aceptaci\xf3n media en StackOverflow: "+C.d.K(o,1)+"%.")],y.E)
if(b2){b0=m?"Reddit temporalmente no disponible":"Pulso de comunidad"
a7.push(new A.l6(b0,m?"Reddit no disponible. Fallback con cach\xe9.":"Tema: "+f+" ("+A.z1(h)+" menciones)."))}b0=A.z1(u)
w=A.z1(s)
l=A.z1(p)
a0=C.d.K(o,0)
a1=A.aTX(n)
a2=(k==null?a3:k.c)!=null?"#"+B.n(k.c):A.z1(h)
return new A.aGj(u,b0,t,w,p,l,a0+"%",a1,a2,C.d.K(g,0)+"%",f,e,m,A.aNa(d[0]),A.aNa(d[1]),A.aNa(d[2]),a7)},
b7A(d,e,f){var x=y.n,w=C.c.c4(B.b([d,e,f,1],x),new A.asw())
return B.b([d/w*100,e/w*100,f/w*100],x)},
aNa(d){var x=y.w
x=B.v(new B.z(B.b([0.36,0.48,0.61,0.74,0.86,1],y.n),new A.asa(d),x),x.h("X.E"))
return x},
z1(d){if(d>=1e6)return C.d.K(d/1e6,1)+"M"
if(d>=1000)return C.d.K(d/1000,1)+"k"
return C.e.k(d)},
KT(d,e,f,g,h,i,j,k,l,m,n){return new A.a1j(f,e,l,i,h,g,j,m,k,n,d,null)},
v8:function v8(d,e){this.e=d
this.a=e},
asx:function asx(d,e,f,g,h,i,j,k){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i
_.r=j
_.w=k},
arW:function arW(d){this.a=d},
asb:function asb(d,e){this.a=d
this.b=e},
arZ:function arZ(d,e,f){this.a=d
this.b=e
this.c=f},
arY:function arY(){},
as_:function as_(){},
as0:function as0(){},
as1:function as1(){},
as2:function as2(){},
as3:function as3(){},
as4:function as4(d,e,f){this.a=d
this.b=e
this.c=f},
as9:function as9(d,e){this.a=d
this.b=e},
as5:function as5(d){this.a=d},
ass:function ass(d){this.a=d},
as6:function as6(){},
as7:function as7(){},
as8:function as8(){},
asc:function asc(){},
ast:function ast(){},
asu:function asu(){},
asd:function asd(d){this.a=d},
ase:function ase(){},
asf:function asf(){},
ask:function ask(){},
asl:function asl(d){this.a=d},
asm:function asm(){},
asn:function asn(){},
aso:function aso(){},
asp:function asp(){},
asq:function asq(){},
asr:function asr(){},
asg:function asg(d){this.a=d},
ash:function ash(){},
asi:function asi(){},
asj:function asj(){},
asw:function asw(){},
asa:function asa(d){this.a=d},
Lm:function Lm(d,e){this.c=d
this.a=e},
a1j:function a1j(d,e,f,g,h,i,j,k,l,m,n,o){var _=this
_.c=d
_.d=e
_.e=f
_.f=g
_.r=h
_.w=i
_.x=j
_.y=k
_.z=l
_.Q=m
_.as=n
_.a=o},
aEz:function aEz(d,e,f,g,h,i){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i},
J4:function J4(d,e){this.c=d
this.a=e},
azQ:function azQ(d){this.a=d},
l6:function l6(d,e){this.a=d
this.b=e},
aGj:function aGj(d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i
_.r=j
_.w=k
_.x=l
_.y=m
_.z=n
_.Q=o
_.as=p
_.at=q
_.ax=r
_.ay=s
_.ch=t},
a4q(d){var x,w="cplusplus",v=C.b.au(d.toLowerCase())
if(v.length===0)return""
v=B.bt(v,"c#","csharp")
v=B.bt(v,"#","sharp")
v=B.bt(v,"c-plus-plus",w)
v=B.bt(v,"c++",w)
v=B.bt(v,"++","plusplus")
v=B.bt(v,"+","plus")
x=B.bb("[^a-z0-9]+",!0,!1,!1)
return B.bt(v,x,"")}},D,H,F,E,G,N,O,L
J=c[1]
B=c[0]
C=c[2]
K=c[25]
I=c[21]
M=c[23]
A=a.updateHolder(c[6],A)
D=c[26]
H=c[10]
F=c[17]
E=c[11]
G=c[15]
N=c[8]
O=c[18]
L=c[19]
A.Ft.prototype={
Rp(d){switch(d.a){case 6:return!0
case 1:case 2:case 0:case 4:case 3:case 5:return!1}},
srz(d){var x=this,w=x.p
if(w===d)return
x.p=d
if(x.Rp(w)||x.Rp(d))x.a4()
else{x.a6=x.bD=null
x.ar()}},
seT(d){var x=this
if(x.ah.j(0,d))return
x.ah=d
x.B=x.a6=x.bD=null
x.ar()},
sbF(d){var x=this
if(x.bM==d)return
x.bM=d
x.B=x.a6=x.bD=null
x.ar()},
cp(d){var x,w=this.p$
if(w!=null){x=w.ai(C.Q,F.kR,w.gci())
switch(this.p.a){case 6:return d.aW(new B.a4(0,d.b,0,d.d).vh(x))
case 1:case 2:case 0:case 4:case 3:case 5:return d.vh(x)}}else return new B.G(B.H(0,d.a,d.b),B.H(0,d.c,d.d))},
br(){var x,w,v=this,u=v.p$
if(u!=null){u.c7(F.kR,!0)
switch(v.p.a){case 6:u=y.e
x=u.a(B.w.prototype.ga_.call(v))
w=new B.a4(0,x.b,0,x.d).vh(v.p$.gu())
v.fy=u.a(B.w.prototype.ga_.call(v)).aW(w)
break
case 1:case 2:case 0:case 4:case 3:case 5:v.fy=y.e.a(B.w.prototype.ga_.call(v)).vh(v.p$.gu())
break}v.a6=v.bD=null}else{u=y.e.a(B.w.prototype.ga_.call(v))
v.fy=new B.G(B.H(0,u.a,u.b),B.H(0,u.c,u.d))}},
HQ(){var x,w,v,u,t,s,r,q,p,o,n=this
if(n.a6!=null)return
x=n.p$
if(x==null){n.bD=!1
x=new B.b9(new Float64Array(16))
x.dB()
n.a6=x}else{w=n.B
if(w==null)w=n.B=n.ah
v=x.gu()
u=B.aWn(n.p,v,n.gu())
x=u.b
t=u.a
s=v.a
r=v.b
q=w.KC(t,new B.B(0,0,0+s,0+r))
p=n.gu()
o=w.KC(x,new B.B(0,0,0+p.a,0+p.b))
p=q.a
n.bD=q.c-p<s||q.d-q.b<r
r=B.pX(o.a,o.b,0)
r.nT(x.a/t.a,x.b/t.b,1,1)
r.dz(-p,-q.b,0,1)
n.a6=r}},
TU(d,e){var x,w,v,u,t=this,s=t.a6
s.toString
x=B.R5(s)
if(x==null){s=t.cx
s===$&&B.a()
w=t.a6
w.toString
v=B.fa.prototype.geq.call(t)
u=t.ch.a
return d.rW(s,e,w,v,u instanceof B.kZ?u:null)}else t.hi(d,e.S(0,x))
return null},
aA(d,e){var x,w,v,u,t=this
if(t.p$==null||t.gu().ga3(0)||t.p$.gu().ga3(0))return
t.HQ()
x=t.bD
x.toString
if(x&&t.dH!==C.k){x=t.cx
x===$&&B.a()
w=t.gu()
v=t.ch
u=v.a
u=u instanceof B.pd?u:null
v.sap(d.lb(x,e,new B.B(0,0,0+w.a,0+w.b),t.galD(),t.dH,u))}else t.ch.sap(t.TU(d,e))},
ct(d,e){var x,w=this
if(!w.gu().ga3(0)){x=w.p$
x=x==null?null:x.gu().ga3(0)
x=x===!0}else x=!0
if(x)return!1
w.HQ()
return d.v_(new A.ald(w),e,w.a6)},
nA(d){return!this.gu().ga3(0)&&!d.gu().ga3(0)},
cO(d,e){var x
if(!(!this.gu().ga3(0)&&!d.gu().ga3(0)))e.xv()
else{this.HQ()
x=this.a6
x.toString
e.dX(x)}}}
A.PG.prototype={
aE(d){var x=new A.Ft(this.e,this.f,B.d2(d),C.k,null,new B.aM(),B.ag(y.v))
x.aD()
x.saV(null)
return x},
aL(d,e){e.srz(this.e)
e.seT(this.f)
e.sbF(B.d2(d))
if(C.k!==e.dH){e.dH=C.k
e.ar()
e.b3()}}}
A.mm.prototype={}
A.yO.prototype={}
A.Ug.prototype={}
A.k4.prototype={}
A.Uh.prototype={}
A.aqI.prototype={}
A.Ue.prototype={}
A.Uf.prototype={}
A.qz.prototype={
nr(){var x=0,w=B.R(y.k),v,u=2,t=[],s=this,r,q,p,o,n,m
var $async$nr=B.S(function(d,e){if(d===1){t.push(e)
x=u}for(;;)switch(x){case 0:u=4
x=7
return B.L(s.a.nr(),$async$nr)
case 7:r=e
q=A.b6K(r)
if(q.r.length===0){o=B.na("technology_profiles.json has no profiles",y.m)
v=o
x=1
break}o=B.n9(q,y.m)
v=o
x=1
break
u=2
x=6
break
case 4:u=3
m=t.pop()
p=B.a7(m)
o=B.na("technology profiles load failed: "+B.n(p),y.m)
v=o
x=1
break
x=6
break
case 3:x=2
break
case 6:case 1:return B.P(v,w)
case 2:return B.O(t.at(-1),w)}})
return B.Q($async$nr,w)}}
A.v8.prototype={
n0(a6,a7){var x,w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f,e=null,d=a7.bp($.AX(),y.F),a0=a7.bp($.a4D(),y.L),a1=a7.bp($.AZ(),y.B),a2=a7.bp($.a4E(),y.r),a3=a7.bp($.aKU(),y.W),a4=a7.bp($.i4(),y.G),a5=a7.bp($.b_R(),y.Z)
if(a0.gdu())x=e
else{w=B.eN(a0,y.a)
x=w==null?e:w.a}if(a1.gdu())v=e
else{w=B.eN(a1,y.x)
v=w==null?e:w.a}w=B.eN(a2,y.u)
u=w==null?e:w.a
w=B.eN(a3,y.S)
t=w==null?e:w.a
w=B.eN(a4,y.J)
s=w==null?e:w.a
w=B.eN(a5,y.k)
r=w==null?e:w.a
q=s==null?e:s.b
p=this.e
o=B.AO(p)
n=r==null?e:r.b
w=!d.b
m=w&&!d.c&&!d.gfg()?A.b7C(n,o):e
l=m!=null
k=l&&n!=null
j=l&&C.b.au(m.b).length!==0?m.b:A.aTX(p)
l=d.gkJ()&&!d.gl3()?u:e
i=w&&!d.c&&!d.gfg()?t:e
h=A.b7v(x,d.gkJ()&&!d.gl3(),l,v,p,i)
g=w&&!d.c&&!d.gfg()&&a5.gdu()&&!k
if(!k){l=!0
if(!a0.gdu())if(!a1.gdu())w=w&&!d.c&&!d.gfg()&&a3.gdu()
else w=l
else w=l
f=w&&h.a===0&&h.e===0}else f=!1
if(g||f)return this.aak(a6,j)
return B.el(new A.asx(this,m,n,q,j,h,d,r))},
PE(d,e){var x=null,w=B.aE(999),v=e.as,u=v==null,t=u?x:v.Aw(C.ao)
t=B.aTE(D.Me,D.a2k,new A.arW(d),B.aqQ(x,x,C.pW,x,x,x,x,x,x,C.fo,x,C.R,C.L0,x,new B.cV(w,D.EL),x,x,C.mX,t,x))
return B.bY(C.F,B.b([t,B.Y("> An\xe1lisis por tecnolog\xeda",x,x,x,x,u?x:v.fT(C.aj,C.ao),x,x)],y.p),C.di,8,8)},
Ew(d,e){return B.el(new A.asb(e,d))},
aa7(d,e){var x,w,v,u,t,s,r,q,p,o=null,n=d.as
if(n.length<2)return B.eO(B.Y("Hist\xf3rico insuficiente para graficar.",o,o,o,o,B.c4(o,o,C.aj,o,o,o,o,o,o,o,o,13,o,o,o,o,o,!0,o,o,o,o,o,o,o,o),o,o),o,o)
x=d.y.c
w=d.z.c
v=d.Q.c
if(!x&&!w&&!v)return B.eO(B.Y("No hay fuentes disponibles para graficar.",o,o,o,o,O.Dj,o,o),o,o)
u=C.c.cZ(n,0,new A.arZ(x,w,v))
t=u<=0?100:Math.ceil(u*1.1/10)*10
s=n.length
r=s-1
q=s<=6?1:C.d.jW(s/5)
s=B.b([],y.t)
if(x)s.push(H.lO(o,3,o,C.as,0.35,o,F.cK,o,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,A.aN9(n,new A.as_())))
if(w)s.push(H.lO(o,3,o,I.d1,0.35,D.rv,F.cK,o,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,A.aN9(n,new A.as0())))
if(v)s.push(H.lO(o,3,o,G.bo,0.35,o,F.cK,o,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,A.aN9(n,new A.as1())))
s=B.cc(H.aes(H.E8(o,o,o,F.j8,E.no(o,!1),G.mg,G.fQ,new E.jK(!0,!0,o,new A.as2(),E.i1(),!1,o,E.rm(),E.i1()),s,F.rn,r,t,0,0,G.hc,F.j9,new E.iW(!0,new E.e8(16,o,new E.ed(!0,new A.as3(),36,t/4,!0,!0),!0),G.b6,G.b6,new E.e8(16,o,new E.ed(!0,new A.as4(r,q,n),22,1,!0,!0),!0)))))
p=B.b([],y.i)
if(x)p.push(M.pi)
if(w)p.push(D.H7)
if(v)p.push(D.GV)
return B.aI(B.b([s,C.U,H.a6D(p)],y.p),C.B,C.l,C.o)},
aak(d,e){return B.el(new A.as9(this,e))},
Ey(){return B.cH(E.wb(new B.ay(C.cJ,B.aI(D.Oj,C.p,C.l,C.o),null),C.az),null,260)},
PM(d,e){var x=null,w=d.aP(0.12),v=B.aE(999),u=B.cp(d.aP(0.35),1)
return new B.dp(C.kS,B.aB(x,B.Y(e,x,x,x,!0,B.c4(x,x,d,x,x,x,x,x,x,x,x,12,x,x,C.z,x,x,!0,x,x,x,x,x,x,x,x),x,x),C.k,x,x,new B.av(w,x,u,v,x,x,C.r),x,x,x,x,C.eo,x,x,x),x)},
aaD(d,e){var x=null,w=new B.bo(x,y.R)
return B.Hk(B.jO(C.bT,d,C.an,!1,x,x,x,x,x,x,x,x,x,x,x,x,x,x,new A.ass(w),x,x,x,x,x,x),x,w,e,x,C.fE,x,C.S)},
aaj(d){var x=null,w=A.aNb(d.at),v=A.aNb(d.ax),u=A.aNb(d.ay),t=E.no(x,!1),s=B.b([H.lO(x,3,x,C.as,0.35,x,F.cK,x,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,w),H.lO(x,3,x,I.d1,0.35,D.rv,F.cK,x,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,v)],y.t)
if(!d.as)s.push(H.lO(x,3,x,G.bo,0.35,x,F.cK,x,!0,!1,!1,!1,F.cM,!1,10,F.cT,!0,C.c4,u))
return H.aes(H.E8(x,x,x,F.j8,t,G.mg,G.fQ,new E.jK(!0,!0,x,new A.as6(),E.i1(),!1,x,E.rm(),E.i1()),s,F.rn,5,100,0,0,G.hc,F.j9,new E.iW(!0,new E.e8(16,x,new E.ed(!0,new A.as7(),34,20,!0,!0),!0),G.b6,G.b6,new E.e8(16,x,new E.ed(!0,new A.as8(),22,1,!0,!0),!0))))}}
A.Lm.prototype={
I(d){var x,w,v,u,t=null,s=this.c,r=s>=45&&s<70
if(s>=70)x=D.l7
else x=r?C.d2:C.bp
w=x.aP(0.12)
v=B.aE(12)
u=B.cp(x.aP(0.35),1)
return B.aB(t,B.aI(B.b([D.a21,B.Y(C.d.K(s,2),t,t,t,t,B.c4(t,t,x,t,t,t,t,t,t,t,t,30,t,t,C.bH,t,t,!0,t,t,t,t,t,t,t,t),t,t)],y.p),C.dC,C.l,C.o),C.k,t,t,new B.av(w,t,u,v,t,t,C.r),t,t,t,t,D.L1,t,t,t)}}
A.a1j.prototype={
I(d){var x,w=this,v=w.as,u=v?w.c:D.J2,t=v?C.a8:C.aj,s=v?C.aj:C.bh,r=C.b.au(w.w)
if(!v)x=w.PR("No disponible",C.bp)
else{v=w.r
x=v.length!==0?w.PR(v,u):null}return B.el(new A.aEz(w,u,t,x,r,s))},
PR(d,e){var x=null,w=e.aP(0.12),v=B.aE(999),u=B.cp(e.aP(0.35),1)
return B.aB(x,B.Y(d,x,x,x,x,B.c4(x,x,e,x,x,x,x,x,x,x,x,11,x,x,C.z,x,x,!0,x,x,x,x,x,x,x,x),x,x),C.k,x,x,new B.av(w,x,u,v,x,x,C.r),x,x,x,x,C.iA,x,x,x)}}
A.J4.prototype={
I(d){var x,w=null,v=B.a0(d).ok,u=B.aE(14),t=B.cp(C.aN,1),s=this.c
if(s.length===0){s=v.z
s=B.b([B.Y("Sin insights disponibles.",w,w,w,w,s==null?w:s.c1(C.aj),w,w)],y.p)}else{x=B.D(s).h("z<1,ay>")
s=B.v(new B.z(s,new A.azQ(v),x),x.h("X.E"))}return B.aB(w,B.aI(s,C.p,C.l,C.o),C.k,w,w,new B.av(C.j,w,t,u,w,w,C.r),w,w,w,w,C.cJ,w,w,w)}}
A.l6.prototype={}
A.aGj.prototype={}
var z=a.updateTypes(["m(k4)","fN(m)","aS(m,ee)","aU(m,ee)","kZ?(kP,h)","yO(a2<@,@>)","k4(a2<@,@>)","qz(f9<qz>)","a5<as<mm>>(hD<as<mm>>)","m(m,k4)","bV(aJ<f,k4>)","bV(aJ<f,m>)","ay(l6)"])
A.ald.prototype={
$2(d,e){return this.a.tI(d,e)},
$S:12}
A.aJ8.prototype={
$1(d){return B.a4f(this.a,d)},
$S:28}
A.aqK.prototype={
$1(d){return A.b6J(d.bh(0,y.N,y.z))},
$S:z+5}
A.aqJ.prototype={
$1(d){var x,w,v,u=d.bh(0,y.N,y.z),t=u.i(0,"date")
t=t==null?null:J.T(t)
if(t==null)t=""
A.vH(u.i(0,"trend_score"))
x=A.vH(u.i(0,"github_score"))
w=A.vH(u.i(0,"so_score"))
v=A.vH(u.i(0,"reddit_score"))
A.a4c(u.i(0,"ranking"))
A.a40(u.i(0,"fuentes"),0)
A.aO5(u.i(0,"available_source_codes"))
return new A.k4(t,x,w,v)},
$S:z+6}
A.aIU.prototype={
$1(d){return J.T(d)},
$S:67}
A.aKw.prototype={
$1(d){return new A.qz(d.bp($.vN(),y.d))},
$S:z+7}
A.aKv.prototype={
$1(d){return this.a2I(d)},
a2I(d){var x=0,w=B.R(y.k),v,u,t,s
var $async$$1=B.S(function(e,f){if(e===1)return B.O(f,w)
for(;;)switch(x){case 0:u=d.bp($.i4().glZ(),y.h)
s=B
x=3
return B.L(y.O.b(u)?u:B.hp(u,y.J),$async$$1)
case 3:t=s.OB(f)
if(!(!t.b&&!t.c&&!t.gfg())){v=new B.as(C.bi,null,"Trend Score temporalmente no disponible",y.k)
x=1
break}v=d.bp($.b_S(),y.I).nr()
x=1
break
case 1:return B.P(v,w)}})
return B.Q($async$$1,w)},
$S:z+8}
A.asx.prototype={
$2(b3,b4){var x,w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f,e,d=this,a0=null,a1="StackOverflow",a2="Contribuci\xf3n por fuente",a3="Prev",a4="Delta",a5="Hallazgos principales",a6=b4.b<980,a7=a6?16:24,a8=d.b,a9=a8!=null&&d.c!=null,b0=d.a,b1=d.e,b2=d.d
if(a9){a9=d.c
x=B.a0(b3).ok
w=A.aTY(a9.d)
v=A.aTY(a9.e)
u=A.b7u(v,w)
a9=a8.e
t=A.arX(a9,"pts")
s=a8.w
r=A.b7x(s)
q=a8.at
p=B.b([],y.E)
o=q.a
if(o!=null)p.push(new A.l6("Fuente dominante",A.aNc(o.d)))
p.push(new A.l6("Cobertura",A.aNc(q.b.c)))
p.push(new A.l6("Momentum",A.aNc(A.b7z(q.c.f))))
q=b2==null?a0:b2.f
n=x.e
if(n==null)n=a0
else n=n.Ax(C.a8,a6?28:32,C.bH)
n=B.Y(b1,a0,a0,a0,a0,n,a0,a0)
b1=E.a4e(b2)
m=x.z
b1=B.Y(b1,a0,a0,a0,a0,m==null?a0:m.c1(C.ai),a0,a0)
b2=C.c.aZ(A.aWr(b2),"\n")
m=x.Q
l=m==null
k=y.p
b2=B.b([n,C.ab,b1,C.bz,B.Y(b2,a0,a0,a0,a0,l?a0:m.c1(C.aj),a0,a0)],k)
if(u.length!==0)b2.push(B.Y(u,a0,a0,a0,a0,l?a0:m.c1(C.aj),a0,a0))
b2.push(C.U)
b1=b0.PM(C.fo,"Ranking global #"+a8.f)
s=b0.PM(A.b7B(s),r)
a9=A.b7w(a9)
n=a9.aP(0.12)
m=B.aE(999)
l=B.cp(a9.aP(0.35),1)
b2.push(B.bY(C.F,B.b([b1,s,new B.dp(K.oV,B.aB(a0,B.bY(C.F,B.b([B.Y(t,a0,a0,a0,!0,B.c4(a0,a0,a9,a0,a0,a0,a0,a0,a0,a0,a0,12,a0,a0,C.z,a0,a0,!0,a0,a0,a0,a0,a0,a0,a0,a0),a0,a0),b0.aaD(B.ek(C.mm,a9,a0,14),"Puntaje total = GH 40% \xb7 SO 35% \xb7 RD 25%.")],k),C.di,2,6),C.k,a0,a0,new B.av(n,a0,l,m,a0,a0,C.r),a0,a0,a0,a0,C.eo,a0,a0,a0),a0)],k),C.N,8,8))
j=b0.Ew(B.aI(b2,C.p,C.l,C.o),new A.Lm(a8.c,a0))
b2=B.b([b0.PE(b3,x),C.ab,j],k)
if(q===!0)b2.push(D.qe)
b2.push(C.by)
a9=a6?300:340
b0=b0.aa7(a8,a6)
b1=B.b([],y.s)
s=a8.y
q=s.c
if(q)b1.push("GitHub")
n=a8.z
m=n.c
if(m)b1.push(a1)
a8=a8.Q
l=a8.c
if(l)b1.push("Reddit")
b2.push(E.lr(a0,b0,a9,a0,"Grafico de lineas por fuente. Fuentes: "+(b1.length===0?"sin fuentes disponibles":C.c.aZ(b1,", "))+". Eje X: snapshots. Eje Y: score por fuente.","C\xf3mo cambia el aporte de GitHub, StackOverflow y Reddit en cada corte.","Evoluci\xf3n del aporte por fuente"))
b2.push(C.by)
a9=x.r
b0=a9==null
b2.push(B.Y(a2,a0,a0,a0,a0,b0?a0:a9.fT(C.a8,C.z),a0,a0))
b2.push(C.U)
b1=A.Hp(s.d)
i=s.f
h=A.arX(i,"")
i=A.KT(q,"GH",C.as,A.aNd(s,v),h,b1,a3,a4,s.b,A.Hp(s.e),A.asv(i))
s=A.Hp(n.d)
b1=n.f
h=A.arX(b1,"")
b1=A.KT(m,"SO",I.d1,A.aNd(n,v),h,s,a3,a4,n.b,A.Hp(n.e),A.asv(b1))
n=A.Hp(a8.d)
s=a8.f
h=A.arX(s,"")
b2.push(B.bY(C.F,B.b([i,b1,A.KT(l,"RD",G.bo,A.aNd(a8,v),h,n,a3,a4,a8.b,A.Hp(a8.e),A.asv(s))],k),C.N,16,16))
b2.push(D.nH)
b2.push(B.Y(a5,a0,a0,a0,a0,b0?a0:a9.fT(C.a8,C.z),a0,a0))
b2.push(C.U)
b2.push(new A.J4(p,a0))
g=b2}else{a8=d.f
a9=d.r
s=!a9.b
if(s&&!a9.c&&!a9.gfg()){q=d.w
q=q==null?a0:q.c}else q=a0
s=s&&!a9.c&&!a9.gfg()
a9=a9.gkJ()&&!a9.gl3()
x=B.a0(b3).ok
f=q!=null&&C.b.au(q).length!==0
q=b2==null?a0:b2.f
n=x.e
if(n==null)n=a0
else n=n.Ax(C.a8,a6?28:32,C.bH)
n=B.Y(b1,a0,a0,a0,a0,n,a0,a0)
b1=E.a4e(b2)
m=x.z
b1=B.Y(b1,a0,a0,a0,a0,m==null?a0:m.c1(C.ai),a0,a0)
b2=C.c.aZ(A.aWr(b2),"\n")
m=x.Q
l=y.p
m=B.aI(B.b([n,C.ab,b1,C.bz,B.Y(b2,a0,a0,a0,a0,m==null?a0:m.c1(C.aj),a0,a0)],l),C.p,C.l,C.o)
j=b0.Ew(m,!s?D.WH:new A.Lm(a8.Q,a0))
b1=B.b([b0.PE(b3,x),C.ab,j,C.ih],l)
if(f)b1.push(D.JO)
if(q===!0&&s)b1.push(D.qe)
b1.push(C.by)
if(s){b2=a6?280:320
b1.push(E.lr("Fallback",b0.aaj(a8),b2,a0,a0,"Serie sintetizada para continuidad visual.","Evoluci\xf3n del aporte por fuente (fallback)"))}b1.push(C.by)
b0=x.r
b2=b0==null
b1.push(B.Y(a2,a0,a0,a0,a0,b2?a0:b0.fT(C.a8,C.z),a0,a0))
b1.push(C.U)
s=B.b([A.KT(!0,"GH",C.as,"Repositorios en tendencia. Se\xf1al t\xe9cnica m\xe1s estable.","",a8.b,"Top","Stars","GitHub",a8.c,a8.d),A.KT(!0,"SO",I.d1,"Preguntas recientes. Calidad de discusi\xf3n en la fuente.","",a8.f,"Aceptaci\xf3n","Top",a1,a8.r,a8.w)],l)
if(a9){a9=a8.as
q=a9?"Fuente no disponible. Continuidad visual con datos cacheados.":"Pulso de la comunidad. Tema dominante: "+a8.z+"."
s.push(A.KT(!a9,"RD",G.bo,q,"",a8.x,"Sentimiento","Tema","Reddit",a8.y,a8.z))}b1.push(B.bY(C.F,s,C.N,16,16))
b1.push(D.nH)
b1.push(B.Y(a5,a0,a0,a0,a0,b2?a0:b0.fT(C.a8,C.z),a0,a0))
b1.push(C.U)
b1.push(new A.J4(a8.ch,a0))
g=b1}e=new B.ay(new B.ad(a7,20,a7,28),B.aI(g,C.p,C.l,C.o),a0)
if(B.ip(b3,a0)!=null)return e
return B.mf(e,a0,a0,a0,a0,C.a6)},
$S:247}
A.arW.prototype={
$0(){return B.tq(this.a).mr("/",null)},
$S:0}
A.asb.prototype={
$2(d,e){var x=null,w=new A.PG(C.F0,D.oI,this.a,x)
if(e.b<980)return B.aI(B.b([this.b,C.cf,new B.du(C.ea,x,x,w,x)],y.p),C.p,C.l,C.o)
return B.c9(B.b([B.cc(this.b),C.dX,new B.ig(1,C.co,new B.du(D.oI,x,x,w,x),x)],y.p),C.p,C.l,C.o,0)},
$S:125}
A.arZ.prototype={
$2(d,e){var x=this.a?e.c:0,w=this.b?e.d:0,v=C.c.c4(B.b([x,w,this.c?e.e:0],y.n),new A.arY())
return v>d?v:d},
$S:z+9}
A.arY.prototype={
$2(d,e){return d>e?d:e},
$S:34}
A.as_.prototype={
$1(d){return d.c},
$S:z+0}
A.as0.prototype={
$1(d){return d.d},
$S:z+0}
A.as1.prototype={
$1(d){return d.e},
$S:z+0}
A.as2.prototype={
$1(d){return E.ta(C.aN,null,null,1)},
$S:z+1}
A.as3.prototype={
$2(d,e){var x=null
return B.Y(C.e.k(C.d.cu(d)),x,x,x,x,D.k5,x,x)},
$S:z+2}
A.as4.prototype={
$2(d,e){var x,w=this,v=null
if(d<0||d>w.a)return C.a2
x=C.d.aB(d)
if(C.e.bt(x,w.b)!==0&&x!==w.c.length-1)return C.a2
return new B.ay(L.fJ,B.Y(A.b7y(w.c[x].a),v,v,v,v,D.k5,v,v),v)},
$S:z+3}
A.as9.prototype={
$2(d,e){var x,w=null,v=e.b<980,u=v?16:24,t=v?300:340,s=this.a,r=B.a0(d).ok.r
r=r==null?w:r.fT(C.a8,C.z)
x=y.p
return B.mf(new B.ay(new B.ad(u,20,u,28),B.aI(B.b([D.CB,C.ab,s.Ew(B.Y(this.b,w,w,w,w,r,w,w),D.WZ),C.U,B.bY(C.F,D.NV,C.N,8,10),C.by,N.aQ1(t,0,3,!0),C.by,D.CC,C.U,B.bY(C.F,B.b([s.Ey(),s.Ey(),s.Ey()],x),C.N,16,16),D.nH,D.CC,C.U,E.wb(new B.ay(C.dD,B.aI(D.NA,C.p,C.l,C.o),w),C.az)],x),C.p,C.l,C.o),w),w,w,w,w,C.a6)},
$S:94}
A.as5.prototype={
$1(d){return new E.bV(d.a,this.a.$1(d.b))},
$S:z+10}
A.ass.prototype={
$0(){var x=this.a.gM()
return x==null?null:x.JM()},
$S:0}
A.as6.prototype={
$1(d){return E.ta(C.aN,null,null,1)},
$S:z+1}
A.as7.prototype={
$2(d,e){var x=null
return B.Y(C.e.k(C.d.cu(d)),x,x,x,x,D.k5,x,x)},
$S:z+2}
A.as8.prototype={
$2(d,e){var x=null
if(d<0||d>5)return C.a2
return new B.ay(L.fJ,B.Y(D.NY[C.d.cu(d)],x,x,x,x,D.k5,x,x),x)},
$S:z+3}
A.asc.prototype={
$1(d){return new E.bV(d.a,d.b)},
$S:z+11}
A.ast.prototype={
$1(d){return d.length!==0},
$S:10}
A.asu.prototype={
$1(d){return d[0].toUpperCase()+C.b.bl(d,1)},
$S:28}
A.asd.prototype={
$1(d){return A.a4q(d.a)===this.a},
$S:732}
A.ase.prototype={
$2(d,e){return d+e.b},
$S:153}
A.asf.prototype={
$2(d,e){return d+e.b},
$S:153}
A.ask.prototype={
$2(d,e){return d+e.b},
$S:733}
A.asl.prototype={
$1(d){return A.a4q(d.a)===this.a},
$S:69}
A.asm.prototype={
$2(d,e){return d+e.b},
$S:88}
A.asn.prototype={
$2(d,e){return d+e.b},
$S:88}
A.aso.prototype={
$1(d){return d.b},
$S:264}
A.asp.prototype={
$2(d,e){return d+e},
$S:34}
A.asq.prototype={
$1(d){return d.f},
$S:734}
A.asr.prototype={
$2(d,e){return d+e},
$S:34}
A.asg.prototype={
$1(d){var x=d.b
return A.a4q(x.length!==0?x:d.c)===this.a},
$S:128}
A.ash.prototype={
$1(d){return d.d},
$S:735}
A.asi.prototype={
$1(d){return d!=null},
$S:736}
A.asj.prototype={
$0(){return null},
$S:38}
A.asw.prototype={
$2(d,e){return d>e?d:e},
$S:34}
A.asa.prototype={
$1(d){return C.d.cD(this.a*d,0,100)},
$S:1}
A.aEz.prototype={
$2(d,e){var x,w,v,u,t,s,r,q,p=this,o=null,n=e.b,m=isFinite(n)?Math.min(n,330):330
n=B.aE(14)
x=p.b
w=B.b([new B.b4(0,C.C,C.m.aP(0.04),C.jp,10)],y.V)
v=B.aB(o,o,C.k,o,o,new B.av(x,o,o,B.aE(999),o,o,C.r),o,10,o,D.KX,o,o,o,10)
u=p.a
t=p.c
s=y.p
r=B.b([B.Y(u.d+" \xb7 "+u.e,o,o,o,o,B.c4(o,o,t,o,o,o,o,o,o,o,o,13,o,o,C.z,o,1.3,!0,o,o,o,o,o,o,o,o),o,o)],s)
q=p.d
if(q!=null)C.c.O(r,B.b([C.ab,q],s))
v=B.c9(B.b([v,C.cu,B.cc(B.aI(r,C.p,C.l,C.o))],s),C.p,C.l,C.o,0)
r=u.as?u.f:"\u2014"
t=B.Y(r,o,o,o,o,B.c4(o,o,t,o,o,o,o,o,o,o,o,32,o,o,C.bH,o,o,!0,o,o,o,o,o,o,o,o),o,o)
r=p.e
if(r.length===0)r=" "
q=p.f
return B.aB(o,B.aI(B.b([v,C.aV,t,C.cv,new B.dp(D.EZ,B.Y(r,o,o,o,o,B.c4(o,o,q,o,o,o,o,o,o,o,o,13,o,o,o,o,1.35,!0,o,o,o,o,o,o,o,o),o,o),o),C.aV,D.K4,C.aV,B.bY(C.F,B.b([B.Y(u.x+": "+u.y,o,o,o,o,B.c4(o,o,q,o,o,o,o,o,o,o,o,13,o,o,o,o,o,!0,o,o,o,o,o,o,o,o),o,o),B.Y(u.z+": "+u.Q,o,o,o,o,B.c4(o,o,q,o,o,o,o,o,o,o,o,13,o,o,o,o,o,!0,o,o,o,o,o,o,o,o),o,o)],s),C.N,6,12)],s),C.p,C.l,C.o),C.k,o,o,new B.av(C.j,o,new B.dx(C.q,C.q,C.q,new B.bm(x,4,C.D,-1)),n,w,o,C.r),o,o,o,o,C.cJ,o,o,m)},
$S:245}
A.azQ.prototype={
$1(d){var x,w=null,v=B.aB(w,w,C.k,w,w,new B.av(C.as,w,w,B.aE(999),w,w,C.r),w,8,w,K.lB,w,w,w,8),u=this.a,t=u.x
t=t==null?w:t.fT(C.a8,C.z)
t=B.Y(d.a,w,w,w,w,t,w,w)
u=u.z
u=u==null?w:u.YI(C.ai,1.3)
x=y.p
return new B.ay(D.KQ,B.c9(B.b([v,C.k_,B.cc(B.aI(B.b([t,C.bz,B.Y(d.b,w,w,w,w,u,w,w)],x),C.p,C.l,C.o))],x),C.p,C.l,C.o,0),w)},
$S:z+12};(function installTearOffs(){var x=a._instance_2u
x(A.Ft.prototype,"galD","TU",4)})();(function inheritance(){var x=a.inherit,w=a.inheritMany
x(A.Ft,B.FD)
w(B.jC,[A.ald,A.asx,A.asb,A.arZ,A.arY,A.as3,A.as4,A.as9,A.as7,A.as8,A.ase,A.asf,A.ask,A.asm,A.asn,A.asp,A.asr,A.asw,A.aEz])
x(A.PG,B.aU)
w(B.h0,[A.aJ8,A.aqK,A.aqJ,A.aIU,A.aKw,A.aKv,A.as_,A.as0,A.as1,A.as2,A.as5,A.as6,A.asc,A.ast,A.asu,A.asd,A.asl,A.aso,A.asq,A.asg,A.ash,A.asi,A.asa,A.azQ])
w(B.t,[A.mm,A.yO,A.Ug,A.k4,A.Uh,A.aqI,A.Ue,A.Uf,A.qz,A.l6,A.aGj])
x(A.v8,B.wt)
w(B.jB,[A.arW,A.ass,A.asj])
w(B.ak,[A.Lm,A.a1j,A.J4])})()
B.rb(b.typeUniverse,JSON.parse('{"Ft":{"F":[],"aL":["F"],"w":[],"ao":[]},"PG":{"aU":[],"ap":[],"e":[]},"v8":{"a1":[],"e":[]},"Lm":{"ak":[],"e":[]},"a1j":{"ak":[],"e":[]},"J4":{"ak":[],"e":[]}}'))
var y=(function rtii(){var x=B.a8
return{L:x("bL<as<fs>>"),r:x("bL<as<jd>>"),G:x("bL<as<dM>>"),B:x("bL<as<eX>>"),Z:x("bL<as<mm>>"),W:x("bL<as<fU>>"),e:x("a4"),F:x("jE"),v:x("dX"),a:x("as<fs>"),u:x("as<jd>"),J:x("as<dM>"),x:x("as<eX>"),k:x("as<mm>"),S:x("as<fU>"),d:x("nb"),D:x("bV"),h:x("as<dM>/"),O:x("a5<as<dM>>"),V:x("o<b4>"),i:x("o<cL>"),t:x("o<cr>"),s:x("o<k>"),p:x("o<e>"),E:x("o<l6>"),n:x("o<m>"),R:x("bo<kY>"),j:x("N<@>"),f:x("a2<@,@>"),X:x("dB<k,k>"),C:x("z<k,k>"),w:x("z<m,m>"),N:x("k"),U:x("yO"),m:x("mm"),I:x("qz"),H:x("k4"),A:x("a_<k>"),z:x("@"),g:x("N<@>?"),Y:x("a2<@,@>?"),y:x("m?")}})();(function constants(){var x=a.makeConstList
D.oI=new B.e7(1,-1)
D.I3=new B.q(1,0.7490196078431373,0.8588235294117647,0.996078431372549,C.f)
D.EL=new B.bm(D.I3,1,C.D,-1)
D.EZ=new B.a4(0,1/0,36,1/0)
D.GV=new E.cL("Reddit",G.bo,G.b_)
D.H7=new E.cL("StackOverflow",I.d1,G.b_)
D.l7=new B.q(1,0.08627450980392157,0.6392156862745098,0.2901960784313726,C.f)
D.J2=new B.q(1,0.796078431372549,0.8352941176470589,0.9607843137254902,C.f)
D.qe=new B.ne("Modo degradado: algunos datasets no estuvieron disponibles.",null,C.iw,null,null)
D.JO=new B.ne("Bridge no disponible. Usando datos legacy (CSV) para mantener el an\xe1lisis.",null,C.JN,null,null)
D.K4=new B.CB(null,null)
D.KQ=new B.ad(0,0,0,12)
D.KX=new B.ad(0,3,0,0)
D.L1=new B.ad(12,9,12,9)
D.LT=new B.bw(62834,"MaterialIcons",null,!0)
D.Me=new B.kE(D.LT,18,null,null,null)
D.WS=new E.hN(220,12,null)
D.CB=new E.hN(180,12,null)
D.WR=new E.hN(200,12,null)
D.NA=x([D.WS,C.aV,D.CB,C.aV,D.WR],y.p)
D.WV=new E.mg(110,24,null)
D.WW=new E.mg(120,24,null)
D.NV=x([G.CD,D.WV,D.WW],y.p)
D.rv=x([6,4],B.a8("o<f>"))
D.NY=x(["Mar","May","Jul","Sep","Nov","Feb"],y.s)
D.WO=new E.hN(120,14,null)
D.WL=new E.uS(20,null,C.hN,null)
D.WP=new E.hN(160,12,null)
D.WN=new E.hN(120,12,null)
D.Oj=x([D.WO,C.aV,D.WL,C.U,D.WP,C.aV,D.WN],y.p)
D.PC=x(["github","stackoverflow","reddit"],y.s)
D.WH=new B.cG(280,null,C.q3,null)
D.nH=new B.cG(null,22,null,null)
D.CC=new E.hN(200,16,null)
D.WZ=new E.mg(72,32,null)
D.CQ=new A.Ue("Cobertura no disponible.")
D.CR=new A.Uf("Movimiento no disponible.")
D.k5=new B.r(!0,C.aj,null,null,null,null,11,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null)
D.a0I=new B.r(!0,C.aj,null,null,null,null,10,C.z,null,0.6,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null)
D.a21=new B.aS("PUNTAJE DE TENDENCIA",null,D.a0I,null,null,null,null,null,null,null)
D.a2k=new B.aS("Inicio",null,null,null,null,null,null,null,null,null)})();(function lazyInitializers(){var x=a.lazyFinal
x($,"bkK","b_S",()=>B.qb(new A.aKw(),y.I))
x($,"bkJ","b_R",()=>B.wT(new A.aKv(),y.k))})()};
(a=>{a["ptED9kyUHG+Sc2Hs9h7yZZhPOsE="]=a.current})($__dart_deferred_initializers__);