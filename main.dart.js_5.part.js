((a,b)=>{a[b]=a[b]||{}})(self,"$__dart_deferred_initializers__")
$__dart_deferred_initializers__.current=function(a,b,c,$){var J,B,C,A={
aSP(d){return new A.Sa(d)},
Sa:function Sa(d){this.a=d},
at:function at(){},
aWQ(d,e){var w,v,u
if(d===e)return!0
w=J.bn(d)
v=J.bn(e)
if(w.gC(d)!==v.gC(e))return!1
for(u=0;u<w.gC(d);++u)if(!A.aOz(w.cj(d,u),v.cj(e,u)))return!1
return!0},
ben(d,e){var w
if(d===e)return!0
if(d.gC(d)!==e.gC(e))return!1
for(w=d.gY(d);w.t();)if(!e.cN(0,new A.aKs(w.gJ())))return!1
return!0},
be0(d,e){var w,v
if(d===e)return!0
if(d.gC(d)!==e.gC(e))return!1
for(w=d.gbZ(),w=w.gY(w);w.t();){v=w.gJ()
if(!e.ad(v)||!A.aOz(d.i(0,v),e.i(0,v)))return!1}return!0},
aOz(d,e){var w
if(d==null?e==null:d===e)return!0
if(typeof d=="number"&&typeof e=="number")return!1
else{w=x.E
if(w.b(d))w=w.b(e)
else w=!1
if(w)return J.d(d,e)
else{w=x.Z
if(w.b(d)&&w.b(e))return A.ben(d,e)
else{w=x.N
if(w.b(d)&&w.b(e))return A.aWQ(d,e)
else{w=x.f
if(w.b(d)&&w.b(e))return A.be0(d,e)
else{w=d==null?null:J.Z(d)
if(w!=(e==null?null:J.Z(e)))return!1
else if(!J.d(d,e))return!1}}}}}return!0},
aNO(d,e){var w,v,u,t={}
t.a=d
t.b=e
if(x.f.b(e)){C.c.aq(A.aRy(e.gbZ(),new A.aI_(),x.A),new A.aI0(t))
return t.a}w=x.Z.b(e)?t.b=A.aRy(e,new A.aI1(),x.A):e
if(x.N.b(w)){for(w=J.b8(w);w.t();){v=w.gJ()
u=t.a
t.a=(u^A.aNO(u,v))>>>0}return(t.a^J.aT(t.b))>>>0}d=t.a=d+J.I(w)&536870911
d=t.a=d+((d&524287)<<10)&536870911
return d^d>>>6},
be1(d,e){return d.k(0)+"("+new B.z(e,new A.aKe(),B.D(e).h("z<1,k>")).aZ(0,", ")+")"},
aKs:function aKs(d){this.a=d},
aI_:function aI_(){},
aI0:function aI0(d){this.a=d},
aI1:function aI1(){},
aKe:function aKe(){},
NA:function NA(d,e){this.a=d
this.b=e},
bcW(d,e){var w=null
return A.aTn(e.w,B.Y(e.r,w,w,w,w,w,w,w),8)},
a5p(d,e,f){var w,v,u,t=B.U(d.a,e.a,f)
t.toString
w=d.c
v=e.c
u=B.U(w.c,v.c,f)
u.toString
return new A.e8(t,e.b,new A.ed(v.a,v.b,u,B.U(w.d,v.d,f),!0,!0),!0)},
aR3(d,e,f){var w=A.a5p(d.b,e.b,f),v=A.a5p(d.d,e.d,f),u=A.a5p(d.e,e.e,f)
return new A.iW(!0,w,A.a5p(d.c,e.c,f),v,u)},
aR2(d,e,f){return new A.jK(!0,!0,B.U(d.c,e.c,f),e.d,e.e,e.f,B.U(d.r,e.r,f),e.w,e.x)},
beq(d){return!0},
bcZ(d){return D.Lt},
ta(d,e,f,g){var w
if(d==null)w=f==null?C.m:null
else w=d
return new A.fN(w,f,g,e)},
aSM(d,e,f){var w,v=A.i3(d.a,e.a,f,A.bcd(),x.U)
v.toString
w=A.i3(d.b,e.b,f,A.bcf(),x.n)
w.toString
return new A.Fd(v,w)},
b3o(d,e,f){var w,v,u,t=B.U(d.a,e.a,f)
t.toString
w=B.U(d.b,e.b,f)
w.toString
v=B.E(d.c,e.c,f)
u=B.nx(d.d,e.d,f)
if(v==null)v=u==null?C.j:null
return new A.jP(t,w,v,u)},
b7P(d,e,f){var w,v,u,t=B.U(d.a,e.a,f)
t.toString
w=B.U(d.b,e.b,f)
w.toString
v=B.E(d.c,e.c,f)
u=B.nx(d.d,e.d,f)
if(v==null)v=u==null?C.j:null
return new A.k8(t,w,v,u)},
b3n(d,e,f){var w,v,u,t,s,r=B.U(d.e,e.e,f)
r.toString
w=d.w
v=e.w
u=B.lw(w.b,v.b,f)
u.toString
t=B.bs(w.c,v.c,f)
t=A.b3l(B.aL9(w.d,v.d,f),v.e,v.f,u,!1,t)
u=B.E(d.a,e.a,f)
v=B.nx(d.b,e.b,f)
w=B.U(d.c,e.c,f)
w.toString
s=A.i3(d.d,e.d,f,A.Mv(),x.S)
if(u==null)u=v==null?C.m:null
return new A.ij(r,e.f,e.r,t,e.x,u,v,w,s)},
b7O(d,e,f){var w,v,u,t,s,r=B.U(d.e,e.e,f)
r.toString
w=d.w
v=e.w
u=B.lw(w.b,v.b,f)
u.toString
t=B.bs(w.c,v.c,f)
t=A.b7M(B.aL9(w.d,v.d,f),v.e,v.f,u,!1,t)
u=B.E(d.a,e.a,f)
v=B.nx(d.b,e.b,f)
w=B.U(d.c,e.c,f)
w.toString
s=A.i3(d.d,e.d,f,A.Mv(),x.S)
if(u==null)u=v==null?C.m:null
return new A.iz(r,e.f,e.r,t,e.x,u,v,w,s)},
b3l(d,e,f,g,h,i){return new A.Qi(f,!1,g,i,d,e)},
b3m(d){return C.d.K(d.e,1)},
b7M(d,e,f,g,h,i){return new A.US(f,!1,g,i,d,e)},
b7N(d){return C.d.K(d.e,1)},
aQY(d,e,f){var w,v=A.i3(d.a,e.a,f,A.bcc(),x.O)
v.toString
w=A.i3(d.b,e.b,f,A.bce(),x.R)
w.toString
return new A.D0(v,w,!0)},
Bl:function Bl(){},
w5:function w5(d,e){this.a=d
this.b=e},
ee:function ee(d,e){this.r=d
this.w=e},
ed:function ed(d,e,f,g,h,i){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i},
Tz:function Tz(){},
e8:function e8(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
iW:function iW(d,e,f,g,h){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h},
bV:function bV(d,e){this.a=d
this.b=e},
jK:function jK(d,e,f,g,h,i,j,k,l){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i
_.r=j
_.w=k
_.x=l},
fN:function fN(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
Fd:function Fd(d,e){this.a=d
this.b=e},
jP:function jP(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
k8:function k8(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
ij:function ij(d,e,f,g,h,i,j,k,l){var _=this
_.e=d
_.f=e
_.r=f
_.w=g
_.x=h
_.a=i
_.b=j
_.c=k
_.d=l},
iz:function iz(d,e,f,g,h,i,j,k,l){var _=this
_.e=d
_.f=e
_.r=f
_.w=g
_.x=h
_.a=i
_.b=j
_.c=k
_.d=l},
Qi:function Qi(d,e,f,g,h,i){var _=this
_.f=d
_.a=e
_.b=f
_.c=g
_.d=h
_.e=i},
US:function US(d,e,f,g,h,i){var _=this
_.f=d
_.a=e
_.b=f
_.c=g
_.d=h
_.e=i},
D0:function D0(d,e,f){this.a=d
this.b=e
this.c=f},
VB:function VB(){},
VF:function VF(){},
XJ:function XJ(){},
XV:function XV(){},
XX:function XX(){},
XY:function XY(){},
Yp:function Yp(){},
Yo:function Yo(){},
Yq:function Yq(){},
a_z:function a_z(){},
a16:function a16(){},
a17:function a17(){},
a2G:function a2G(){},
a2F:function a2F(){},
a2H:function a2H(){},
a5l:function a5l(){},
w3:function w3(){},
Bm:function Bm(d,e,f){this.c=d
this.d=e
this.a=f},
a5n:function a5n(d){this.a=d},
a5m:function a5m(d){this.a=d},
aTn(d,e,f){return new A.Gt(d,f,e,null)},
Gt:function Gt(d,e,f,g){var _=this
_.c=d
_.d=e
_.e=f
_.a=g},
KQ:function KQ(d){var _=this
_.d=d
_.c=_.a=_.e=null},
b69(d,e,f){var w=B.D(f),v=w.h("z<1,hx>")
v=B.v(new B.z(f,new A.aoT(),v),v.h("X.E"))
w=w.h("z<1,e>")
w=B.v(new B.z(f,new A.aoU(),w),w.h("X.E"))
return new A.TA(e,d,v,w,null)},
b0p(d,e,f){var w,v=null,u=B.ag(x.I),t=J.aM7(4,x.G)
for(w=0;w<4;++w)t[w]=new B.oe(v,C.aX,C.W,new B.hV(1),v,v,v,v,C.aE,v)
u=new A.Nr(f,d,e,u,t,!0,0,v,v,new B.aM(),B.ag(x.v))
u.aD()
return u},
TA:function TA(d,e,f,g,h){var _=this
_.e=d
_.f=e
_.r=f
_.c=g
_.a=h},
aoT:function aoT(){},
aoU:function aoU(){},
Nr:function Nr(d,e,f,g,h,i,j,k,l,m,n){var _=this
_.v=d
_.T=e
_.W=f
_.a7=g
_.JR$=h
_.auS$=i
_.dG$=j
_.ae$=k
_.dd$=l
_.dy=m
_.b=_.fy=null
_.c=0
_.y=_.d=null
_.z=!0
_.Q=null
_.as=!1
_.at=null
_.ay=$
_.ch=n
_.CW=!1
_.cx=$
_.cy=!0
_.db=!1
_.dx=$},
aA6:function aA6(d,e){this.a=d
this.b=e},
a5o:function a5o(){},
hx:function hx(d,e){this.a=d
this.b=e},
kq:function kq(d,e){this.a=d
this.b=e},
VC:function VC(){},
VD:function VD(){},
VE:function VE(){},
HR:function HR(){},
uR:function uR(d,e,f,g){var _=this
_.c=d
_.d=e
_.e=f
_.a=g},
aoV:function aoV(d){this.a=d},
aoW:function aoW(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
aoX:function aoX(d,e,f,g,h,i){var _=this
_.a=d
_.b=e
_.c=f
_.d=g
_.e=h
_.f=i},
HS:function HS(d,e,f,g){var _=this
_.c=d
_.d=e
_.e=f
_.a=g},
no(d,e){var w=d==null?B.cp(C.m,1):d
return new A.PI(e!==!1,w)},
NK:function NK(){},
PI:function PI(d,e){this.a=d
this.b=e},
wP:function wP(){},
D5:function D5(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.d=g},
NO:function NO(){},
aav:function aav(d,e){this.a=d
this.b=e},
VV:function VV(){},
XR:function XR(){},
XS:function XS(){},
XZ:function XZ(){},
Bu:function Bu(){},
q3:function q3(d,e,f,g){var _=this
_.a=d
_.b=e
_.c=f
_.$ti=g},
dQ:function dQ(){},
PM:function PM(d){this.a=d},
PN:function PN(d){this.a=d},
PO:function PO(d){this.a=d},
D7:function D7(){},
D8:function D8(){},
PR:function PR(d){this.a=d},
Da:function Da(){},
wO:function wO(d){this.a=d},
PL:function PL(d){this.a=d},
PK:function PK(d){this.a=d},
D6:function D6(d){this.a=d},
PP:function PP(d){this.a=d},
PQ:function PQ(d){this.a=d},
D9:function D9(d){this.a=d},
us:function us(){},
akT:function akT(d){this.a=d},
akU:function akU(d){this.a=d},
akV:function akV(d){this.a=d},
akW:function akW(d){this.a=d},
akX:function akX(d){this.a=d},
akY:function akY(d){this.a=d},
akZ:function akZ(d){this.a=d},
al_:function al_(d){this.a=d},
al0:function al0(d){this.a=d},
al1:function al1(d){this.a=d},
al2:function al2(d){this.a=d},
al3:function al3(d){this.a=d},
al4:function al4(d){this.a=d},
aed:function aed(d,e){this.a=d
this.b=e},
PJ:function PJ(){},
XW:function XW(){},
aLg(d,e){var w,v,u,t,s,r,q,p,o=d.ch,n=B.bk(o.length,0,!1,x.V),m=B.D(o),l=new B.z(o,new A.a5v(),m.h("z<1,m>")).c4(0,new A.a5w()),k=e-l,j=new A.a5z(k,d,n)
switch(d.cx.a){case 0:for(w=d.CW,v=0,u=0;u<o.length;++u){t=o[u]
n[u]=v+t.gd9()/2
s=u===o.length-1?0:w
v+=t.gd9()+s}if(v>e)j.$0()
break
case 1:w=d.CW
r=e-(l+w*(o.length-1))
for(v=0,u=0;u<o.length;++u){t=o[u]
n[u]=r+v+t.gd9()/2
s=u===o.length-1?0:w
v+=t.gd9()+s}if(v>e)j.$0()
break
case 2:w=d.CW
r=(e-(l+w*(o.length-1)))/2
for(v=0,u=0;u<o.length;++u){t=o[u]
n[u]=r+v+t.gd9()/2
s=u===o.length-1?0:w
v+=t.gd9()+s}if(v>e)j.$0()
break
case 5:q={}
p=o.length
q.a=0
new B.cy(o,m.h("cy<1>")).aq(0,new A.a5x(q,k/(p-1),n))
break
case 4:q={}
p=o.length
q.a=0
new B.cy(o,m.h("cy<1>")).aq(0,new A.a5y(q,k/(p*2),n))
break
case 3:j.$0()
break}return n},
a5v:function a5v(){},
a5w:function a5w(){},
a5z:function a5z(d,e,f){this.a=d
this.b=e
this.c=f},
a5A:function a5A(d,e,f){this.a=d
this.b=e
this.c=f},
a5x:function a5x(d,e,f){this.a=d
this.b=e
this.c=f},
a5y:function a5y(d,e,f){this.a=d
this.b=e
this.c=f},
a8_(d,e){var w,v
if(e!=null){w=B.D(e).h("z<1,m>")
v=B.v(new B.z(e,new A.a80(),w),w.h("X.E"))
return A.bcS(d,new A.Od(v,x.C))}else return d},
a80:function a80(){},
O4:function O4(d,e){this.a=d
this.b=e},
bcS(d,e){var w,v,u,t,s,r,q,p,o,n,m,l=B.cq($.aa().w)
for(w=B.b([],x.B),v=new B.E2(d,!1,w),u=e.a,t=l.e;v.t();){s=v.c
if(s===0||v.f)B.ab(B.S3('PathMetricIterator is not pointing to a PathMetric. This can happen in two situations:\n- The iteration has not started yet. If so, call "moveNext" to start iteration.\n- The iterator ran out of elements. If so, check that "moveNext" returns true prior to calling "current".'));--s
r=new B.E1(v,s)
v.v7()
q=w[s].b
q===$&&B.a()
q.a.length()
p=0
o=!0
for(;;){v.v7()
q=w[s].b
q===$&&B.a()
if(!(p<q.a.length()))break
q=e.b
if(q>=u.length)q=e.b=0
e.b=q+1
n=u[q]
if(o){q=new B.B1(d.auQ(r,p,p+n,!0),C.h,null)
t.push(q)
m=l.d
if(m!=null)q.fR(m)}p+=n
o=!o}}return l},
Od:function Od(d,e){this.a=d
this.b=0
this.$ti=e},
asK:function asK(){},
wb(d,e){return new A.O6(e,d,null)},
auM:function auM(d,e){this.a=d
this.b=e},
O6:function O6(d,e,f){this.x=d
this.Q=e
this.a=f},
auL:function auL(d,e,f,g,h,i,j,k){var _=this
_.w=d
_.x=$
_.a=e
_.b=f
_.c=g
_.d=h
_.e=i
_.f=j
_.r=k},
FF:function FF(d,e,f,g,h){var _=this
_.v=d
_.T=null
_.W=e
_.p$=f
_.dy=g
_.b=_.fy=null
_.c=0
_.y=_.d=null
_.z=!0
_.Q=null
_.as=!1
_.at=null
_.ay=$
_.ch=h
_.CW=!1
_.cx=$
_.cy=!0
_.db=!1
_.dx=$},
alC:function alC(d){this.a=d},
a06:function a06(){},
FT:function FT(d,e,f){this.e=d
this.c=e
this.a=f},
lr(d,e,f,g,h,i,j){return new A.O8(j,i,e,f,d,g,h,null)},
O8:function O8(d,e,f,g,h,i,j,k){var _=this
_.c=d
_.d=e
_.e=f
_.f=g
_.r=h
_.w=i
_.x=j
_.a=k},
BN:function BN(d,e){this.a=d
this.b=e},
cL:function cL(d,e,f){this.a=d
this.b=e
this.c=f},
iT:function iT(d,e){this.c=d
this.a=e},
a6E:function a6E(d){this.a=d},
vu:function vu(d,e,f){this.c=d
this.d=e
this.a=f},
YR:function YR(d,e){this.c=d
this.a=e},
aMR(d,e,f){return new A.uS(e,f,d,null)},
uS:function uS(d,e,f,g){var _=this
_.c=d
_.d=e
_.e=f
_.a=g},
hN:function hN(d,e,f){this.c=d
this.d=e
this.a=f},
mg:function mg(d,e,f){this.c=d
this.d=e
this.a=f},
jA:function jA(d,e,f,g,h){var _=this
_.c=d
_.r=e
_.w=f
_.x=g
_.a=h},
aRy(d,e,f){var w=B.v(d,f)
C.c.b6(w,e)
return w},
b0w(d){var w=d.d
if(w.b===0&&d.a.b===0&&d.b.b===0&&d.c.b===0)return!1
if(w.a.gcw()===0&&d.a.a.gcw()===0&&d.b.a.gcw()===0&&d.c.a.gcw()===0)return!1
return!0},
a7b(d,e){var w=1-e/100
return B.aV(d.ged(),C.d.aB(d.gLV()*w),C.d.aB(d.gDq()*w),C.d.aB(d.gIs()*w))},
aR1(d){var w=d.a,v=w?d.b.d.b:0,u=w?d.b.a.b:0,t=w?d.b.b.b:0
return new B.ad(v,u,t,w?d.b.c.b:0)},
aLL(d){var w=A.aoS(d.b),v=A.aoS(d.c),u=A.aoS(d.d),t=A.aoS(d.e)
return new B.ad(w,v,u,t)},
b4s(d){var w
if(d.c===0){d.sd0(null)
w=B.bi(d.r)
d.r=B.aV(0,w.D()>>>16&255,w.D()>>>8&255,w.D()&255).gq()}},
b4r(d,e,f,g){if(f!=null){d.r=C.m.gq()
d.sd0(f.lP(g))}else{d.r=(e==null?C.w:e).gq()
d.sd0(null)}},
aoS(d){var w=d.b!=null&&d.a!==0?0+d.a:0,v=d.c
return v.a&&v.c!==0?w+v.c:w},
i3(d,e,f,g,h){var w,v,u,t=d!=null
if(t&&e!=null&&d.length===e.length){w=d.length
v=J.lJ(w,h)
for(u=0;u<w;++u)v[u]=g.$3(d[u],e[u],f)
return v}else if(t&&e!=null){w=e.length
v=J.lJ(w,h)
for(u=0;u<w;++u){t=u>=d.length?e[u]:d[u]
v[u]=g.$3(t,e[u],f)}return v}else return e},
bdO(d,e,f){return C.d.aB(d+(e-d)*f)},
a4e(d){var w,v,u="Per\xedodo de an\xe1lisis: \xfaltimos 12 meses",t=d==null
if((t?null:d.a==="1.1.0")===!0)return"Per\xedodo de an\xe1lisis no acreditado"
if(t)return u
w=B.kw(d.c)
v=B.kw(d.d)
if(w==null||v==null)return u
return"Per\xedodo de an\xe1lisis: "+B.f8(w)+"-"+B.f8(v)}},D
J=c[1]
B=c[0]
C=c[2]
A=a.updateHolder(c[11],A)
D=c[15]
A.Sa.prototype={
k(d){return"ReachabilityError: "+this.a}}
A.at.prototype={
j(d,e){var w
if(e==null)return!1
if(this!==e)w=x.E.b(e)&&B.y(this)===B.y(e)&&A.aWQ(this.gbA(),e.gbA())
else w=!0
return w},
gA(d){var w=B.hf(B.y(this)),v=C.c.cZ(this.gbA(),0,A.bd7()),u=v+((v&67108863)<<3)&536870911
u^=u>>>11
return(w^u+((u&16383)<<15)&536870911)>>>0},
k(d){var w=$.aQW
if(w==null){$.aQW=!1
w=!1}if(w)return A.be1(B.y(this),this.gbA())
return B.y(this).k(0)}}
A.NA.prototype={
H(){return"BarChartAlignment."+this.b}}
A.Bl.prototype={
gbA(){var w=this
return[w.c,w.d,w.e,w.f,w.r,w.w,w.x,w.y,w.z,w.Q,w.as,w.a,w.b,w.at]}}
A.w5.prototype={
H(){return"AxisSide."+this.b}}
A.ee.prototype={}
A.ed.prototype={
gbA(){var w=this
return[w.a,w.b,w.c,w.d,!0,!0]}}
A.Tz.prototype={
gbA(){return[!1,0,0,0]}}
A.e8.prototype={
gbA(){return[this.b,this.a,this.c,!0]}}
A.iW.prototype={
gbA(){var w=this
return[!0,w.b,w.c,w.d,w.e]}}
A.bV.prototype={
k(d){return"("+B.n(this.a)+", "+B.n(this.b)+")"},
j(d,e){var w,v=this
if(e==null)return!1
if(v===e)return!0
if(!(e instanceof A.bV))return!1
w=v.a
if(isNaN(w)&&isNaN(v.b)&&isNaN(e.a)&&isNaN(e.b))return!0
return e.a===w&&e.b===v.b},
gA(d){return C.d.gA(this.a)^C.d.gA(this.b)}}
A.jK.prototype={
gbA(){var w=this
return[!0,!0,w.c,w.d,w.e,w.f,w.r,w.w,w.x]}}
A.fN.prototype={
gbA(){var w=this
return[w.a,w.b,w.c,w.d]}}
A.Fd.prototype={
gbA(){return[this.a,this.b]}}
A.jP.prototype={
gbA(){var w=this
return[w.a,w.b,w.c,w.d]}}
A.k8.prototype={
gbA(){var w=this
return[w.a,w.b,w.c,w.d]}}
A.ij.prototype={
gbA(){var w=this
return[w.e,w.w,w.a,w.c,w.d,w.f,w.r,w.x]}}
A.iz.prototype={
gbA(){var w=this
return[w.e,w.w,w.a,w.c,w.d,w.f,w.r,w.x]}}
A.Qi.prototype={
gbA(){var w=this
return[w.f,!1,w.b,w.c,w.d,w.e]}}
A.US.prototype={
gbA(){var w=this
return[w.f,!1,w.b,w.c,w.d,w.e]}}
A.D0.prototype={
gbA(){return[this.a,this.b,!0]}}
A.VB.prototype={}
A.VF.prototype={}
A.XJ.prototype={}
A.XV.prototype={}
A.XX.prototype={}
A.XY.prototype={}
A.Yp.prototype={}
A.Yo.prototype={}
A.Yq.prototype={}
A.a_z.prototype={}
A.a16.prototype={}
A.a17.prototype={}
A.a2G.prototype={}
A.a2F.prototype={}
A.a2H.prototype={}
A.a5l.prototype={
BO(d,e,f,g,h,i){return new B.fW(this.axn(d,e,f,g,h,i),x.h)},
axn(d,e,f,g,h,i){return function(){var w=d,v=e,u=f,t=g,s=h,r=i
var q=0,p=1,o=[],n,m,l,k,j,a0
return function $async$BO(a1,a2,a3){if(a2===1){o.push(a3)
q=p}for(;;)switch(q){case 0:m=$.iQ().a2R(s,u,v,w)
l=m===s
k=!r&&l?m+v:m
j=m+C.d.lt(u-s,v)*v===u
a0=!t&&j?u-v:u
q=r&&!l?2:3
break
case 2:q=4
return a1.b=s,1
case 4:case 3:n=a0+v/1e5
case 5:if(!(k<=n)){q=6
break}q=7
return a1.b=k,1
case 7:k+=v
q=5
break
case 6:q=t&&!j?8:9
break
case 8:q=10
return a1.b=u,1
case 10:case 9:return 0
case 1:return a1.c=o.at(-1),3}}}}}
A.w3.prototype={
P0(){var w,v=this
$.aa()
w=B.aP()
w.b=C.aB
v.a=w
w=B.aP()
w.b=C.b2
v.b=w
w=B.aP()
w.b=C.b2
v.e=w
w=B.aP()
w.b=C.aB
v.c=w
v.d=B.aP()},
eJ(d,e,f){var w=this
w.O0(d,e,f)
w.au2(e,f)
w.auc(e,f)
w.aub(e,f)},
aub(a3,a4){var w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f,e=this,d=null,a0=a4.a,a1=a3.b,a2=a0.c
if(a2.f){w=a2.r
if(w==null)w=$.iQ().De(a1.a,a0.r-a0.f)
v=$.aKA().BO(a0.w,w,a0.r,!1,a0.f,!1)
for(u=new B.fC(v.a(),v.$ti.h("fC<1>")),t=a1.b,s=a2.w,r=a2.x;u.t();){q=u.b
if(!r.$1(q))continue
p=e.dA(q,a1,a4)
o=new B.h(p,0)
n=new B.h(p,t)
m=s.$1(q)
q=e.a
q===$&&B.a()
l=m.a
k=m.b
j=B.io(o,n)
if(k!=null){q.r=C.m.gq()
q.sd0(k.lP(j))}else{q.r=(l==null?C.w:l).gq()
q.sd0(d)}l=m.c
q.c=l
if(l===0){q.sd0(d)
l=B.bi(q.r)
q.r=B.aV(0,l.D()>>>16&255,l.D()>>>8&255,l.D()&255).gq()}a3.vB(o,n,e.a,m.d)}}i=a2.c
if(i==null)i=$.iQ().De(a1.b,a0.y-a0.x)
v=$.aKA().BO(a0.z,i,a0.y,!1,a0.x,!1)
for(u=new B.fC(v.a(),v.$ti.h("fC<1>")),s=a2.d,h=a1.a,a2=a2.e;u.t();){r=u.b
if(!a2.$1(r))continue
g=s.$1(r)
f=e.bO(r,a1,a4)
o=new B.h(0,f)
n=new B.h(h,f)
r=e.a
r===$&&B.a()
q=g.a
l=g.b
j=B.io(o,n)
if(l!=null){r.r=C.m.gq()
r.sd0(l.lP(j))}else{r.r=(q==null?C.w:q).gq()
r.sd0(d)}q=g.c
r.c=q
if(q===0){r.sd0(d)
q=B.bi(r.r)
r.r=B.aV(0,q.D()>>>16&255,q.D()>>>8&255,q.D()&255).gq()}a3.vB(o,n,e.a,g.d)}},
au2(d,e){var w,v,u=e.a.as
if((u.D()>>>24&255)/255===0)return
w=d.b
v=this.b
v===$&&B.a()
v.r=u.gq()
d.a.fD(new B.B(0,0,0+w.a,0+w.b),this.b)},
auc(d,e){var w,v,u,t,s,r,q,p,o,n=this,m=d.b,l=e.a.e,k=l.b,j=k.length
if(j!==0)for(w=d.a.a,v=m.b,u=0;u<k.length;k.length===j||(0,B.A)(k),++u){t=k[u]
s=B.io(new B.h(n.dA(t.a,m,e),0),new B.h(n.dA(t.b,m,e),v))
r=n.e
r===$&&B.a()
q=t.c
p=t.d
if(p!=null){r.r=C.m.gq()
r.sd0(p.lP(s))}else{r.r=(q==null?C.w:q).gq()
r.sd0(null)}o=n.e.df()
w.drawRect(B.cW(s),o)
o.delete()}l=l.a
k=l.length
if(k!==0)for(j=d.a.a,w=m.a,u=0;u<l.length;l.length===k||(0,B.A)(l),++u){t=l[u]
s=B.io(new B.h(0,n.bO(t.a,m,e)),new B.h(w,n.bO(t.b,m,e)))
v=n.e
v===$&&B.a()
r=t.c
q=t.d
if(q!=null){v.r=C.m.gq()
v.sd0(q.lP(s))}else{v.r=(r==null?C.w:r).gq()
v.sd0(null)}o=n.e.df()
j.drawRect(B.cW(s),o)
o.delete()}},
aua(d,e,f){var w,v
this.O0(d,e,f)
w=e.b
v=f.a.at
if(v.a.length!==0)this.Zs(d,e,f,w)
if(v.b.length!==0)this.auh(d,e,f,w)},
Zs(d,e,a0,a1){var w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f=this
for(w=a0.a.at.a,v=w.length,u=a1.a,t=a1.b,s=e.a,r=s.a,q=0;q<w.length;w.length===v||(0,B.A)(w),++q){p=w[q]
o=p.e
n=f.bO(o,a1,a0)
m=new B.h(0,n)
o=f.bO(o,a1,a0)
l=new B.h(u,o)
if(!(n<0||o<0||n>t||o>t)){n=f.c
n===$&&B.a()
k=p.a
j=p.b
i=B.io(m,l)
if(j!=null){n.r=C.m.gq()
n.sd0(j.lP(i))}else{n.r=(k==null?C.w:k).gq()
n.sd0(null)}k=p.c
n.c=k
if(k===0){n.sd0(null)
k=B.bi(n.r)
n.r=B.aV(0,k.D()>>>16&255,k.D()>>>8&255,k.D()&255).gq()}n.d=p.x
e.vB(m,l,f.c,p.d)
n=p.r
h=n.gd9().d_(0,2)
g=C.d.Z(o,n.gb0().d_(0,2))
J.an(r.save())
r.translate(h,g)
n=n.gCy().a
n===$&&B.a()
n=n.a
n.toString
r.drawPicture(n)
r.restore()
n=p.f
h=n.gd9().d_(0,2)
o=C.d.Z(o,n.gb0().d_(0,2))
k=f.d
k===$&&B.a()
s.Zt(n,new B.h(h,o),k)}}},
auh(a0,a1,a2,a3){var w,v,u,t,s,r,q,p,o,n,m,l,k,j,i,h,g,f,e,d=this
for(w=a2.a.at.b,v=w.length,u=a3.b,t=a3.a,s=a1.a,r=s.a,q=0;q<w.length;w.length===v||(0,B.A)(w),++q){p=w[q]
o=p.e
n=d.dA(o,a3,a2)
m=new B.h(n,0)
o=d.dA(o,a3,a2)
l=new B.h(o,u)
if(!(n<0||o<0||n>t||o>t)){n=d.c
n===$&&B.a()
k=p.a
j=p.b
i=B.io(m,l)
if(j!=null){n.r=C.m.gq()
n.sd0(j.lP(i))}else{n.r=(k==null?C.w:k).gq()
n.sd0(null)}k=p.c
n.c=k
if(k===0){n.sd0(null)
k=B.bi(n.r)
n.r=B.aV(0,k.D()>>>16&255,k.D()>>>8&255,k.D()&255).gq()}n.d=p.x
a1.vB(m,l,d.c,p.d)
n=p.r
h=n.gd9().d_(0,2)
g=n.gb0().d_(0,2)
f=C.d.Z(o,h)
e=C.d.Z(u,g)
J.an(r.save())
r.translate(f,e)
n=n.gCy().a
n===$&&B.a()
n=n.a
n.toString
r.drawPicture(n)
r.restore()
n=p.f
h=n.gd9().d_(0,2)
g=n.gb0().S(0,2)
o=C.d.Z(o,h)
k=C.d.Z(u,g)
j=d.d
j===$&&B.a()
s.Zt(n,new B.h(o,k),j)}}},
dA(d,e,f){var w=f.a,v=w.f,u=w.r-v
if(u===0)return 0
return(d-v)/u*e.a},
bO(d,e,f){var w,v=f.a,u=v.x,t=v.y-u
if(t===0)return e.b
w=e.b
return w-(d-u)/t*w},
Nf(d,e,f,g){var w
switch(f.a){case 0:w=d-e/2+g
break
case 2:w=d+g
break
case 1:w=d-e+g
break
default:w=null}return w}}
A.Bm.prototype={
ga46(){var w,v=this.d.d.b,u=v.b!=null&&v.a!==0
v=v.c
w=v.a&&v.c!==0
return u||w},
ga47(){var w,v=this.d.d.d,u=v.b!=null&&v.a!==0
v=v.c
w=v.a&&v.c!==0
return u||w},
ga48(){var w,v=this.d.d.c,u=v.b!=null&&v.a!==0
v=v.c
w=v.a&&v.c!==0
return u||w},
ga44(){var w,v=this.d.d.e,u=v.b!=null&&v.a!==0
v=v.c
w=v.a&&v.c!==0
return u||w},
a4m(d){var w,v=this,u=null,t=v.d,s=A.aLL(t.d),r=t.a
r=r.a&&A.b0w(r.b)?r.b:u
w=B.b([B.aB(u,v.c,C.k,u,u,new B.av(u,u,r,u,u,u,C.r),u,u,u,s,u,u,u,u)],x.p)
s=new A.a5n(w)
if(v.ga46())C.c.eo(w,s.$1(!0),new A.uR(D.hL,t,new B.G(B.H(1/0,d.a,d.b),B.H(1/0,d.c,d.d)),u))
if(v.ga48())C.c.eo(w,s.$1(!0),new A.uR(D.dq,t,new B.G(B.H(1/0,d.a,d.b),B.H(1/0,d.c,d.d)),u))
if(v.ga47())C.c.eo(w,s.$1(!0),new A.uR(D.hM,t,new B.G(B.H(1/0,d.a,d.b),B.H(1/0,d.c,d.d)),u))
if(v.ga44())C.c.eo(w,s.$1(!0),new A.uR(D.b5,t,new B.G(B.H(1/0,d.a,d.b),B.H(1/0,d.c,d.d)),u))
return w},
I(d){return B.el(new A.a5m(this))}}
A.Gt.prototype={
aj(){return new A.KQ(new B.bo(null,x.F))}}
A.KQ.prototype={
aeA(){switch(this.a.c.a){case 0:var w=C.hI
break
case 1:w=C.hH
break
case 2:w=C.ea
break
case 3:w=C.fb
break
default:w=null}return w},
af1(){var w=this.a
switch(w.c.a){case 0:w=new B.ad(0,0,w.d,0)
break
case 1:w=new B.ad(0,0,0,w.d)
break
case 2:w=new B.ad(w.d,0,0,0)
break
case 3:w=new B.ad(0,w.d,0,0)
break
default:w=null}return w},
aeC(d){this.a.toString
return},
aw(){this.aJ()
$.bG.rx$.push(this.gRO())},
aO(d){this.aX(d)
$.bG.rx$.push(this.gRO())},
I(d){var w,v=this,u=null,t=v.a
t.toString
w=v.af1()
return B.aN7(B.aN6(0,B.aB(v.aeA(),t.e,C.k,u,u,u,u,u,v.d,w,u,u,u,u)),C.h)}}
A.TA.prototype={
aE(d){return A.b0p(this.f,this.r,this.e)},
aL(d,e){var w=this.e
if(e.v!==w){e.v=w
e.a4()}w=this.f
if(e.T!==w){e.T=w
e.a4()}w=this.r
if(e.W!==w){e.W=w
e.a4()}}}
A.Nr.prototype={
ev(d){if(!(d.b instanceof B.ez))d.b=new B.ez(null,null,C.h)},
fc(d){if(this.v===C.aJ)return this.AO(d)
return this.Z4(d)},
aeK(d){switch(this.v.a){case 0:return d.b
case 1:return d.a}},
VG(d){switch(this.v.a){case 0:return d.a
case 1:return d.b}},
cp(d){var w=this.VF(d,B.hv())
switch(this.v.a){case 0:return d.aW(new B.G(w.a,w.b))
case 1:return d.aW(new B.G(w.b,w.a))}},
VF(d,e){var w,v,u,t,s,r,q,p,o=this,n=o.v===C.aJ?d.b:d.d,m=o.ae$
for(w=x.L,v=d.b,u=d.d,t=0,s=0;m!=null;){r=m.b
r.toString
w.a(r)
switch(o.v.a){case 0:q=B.jz(u,null)
break
case 1:q=B.jz(null,v)
break
default:q=null}p=e.$2(m,q)
s+=o.VG(p)
t=Math.max(t,o.aeK(p))
m=r.av$}return new A.aA6(n<1/0?n:s,t)},
br(){var w,v,u,t,s,r,q,p=this,o=x.k.a(B.w.prototype.ga_.call(p)),n=p.VF(o,B.oV()),m=n.a,l=n.b
switch(p.v.a){case 0:p.fy=o.aW(new B.G(m,l))
p.gu()
p.gu()
break
case 1:p.fy=o.aW(new B.G(l,m))
p.gu()
p.gu()
break}w=p.ae$
for(v=x.L,u=0;w!=null;){t=w.b
t.toString
v.a(t)
s=p.W[u]
r=w.fy
q=s.b-p.VG(r==null?B.ab(B.aX("RenderBox was not laid out: "+B.y(w).k(0)+"#"+B.bM(w))):r)/2
switch(p.v.a){case 0:r=new B.h(q,0)
break
case 1:r=new B.h(0,q)
break
default:r=null}t.a=r
w=t.av$;++u}},
ct(d,e){return this.vs(d,e)},
aA(d,e){if(this.gu().ga3(0))return
this.a7.sap(null)
this.rb(d,e)},
m(){this.a7.sap(null)
this.a6Q()}}
A.aA6.prototype={}
A.a5o.prototype={}
A.hx.prototype={
gbA(){return[this.a,this.b]}}
A.kq.prototype={}
A.VC.prototype={}
A.VD.prototype={
ao(d){var w,v,u
this.dC(d)
w=this.ae$
for(v=x.L;w!=null;){w.ao(d)
u=w.b
u.toString
w=v.a(u).av$}},
ag(){var w,v,u
this.dD()
w=this.ae$
for(v=x.L;w!=null;){w.ag()
u=w.b
u.toString
w=v.a(u).av$}}}
A.VE.prototype={}
A.HR.prototype={
m(){var w,v,u
for(w=this.JR$,v=w.length,u=0;u<v;++u)w[u].m()
this.ex()}}
A.uR.prototype={
ghS(){var w,v=this
switch(v.c.a){case 0:w=v.d.d.b
break
case 1:w=v.d.d.c
break
case 2:w=v.d.d.d
break
case 3:w=v.d.d.e
break
default:w=null}return w},
geT(){switch(this.c.a){case 0:var w=C.ea
break
case 1:w=C.fb
break
case 2:w=C.hI
break
case 3:w=C.hH
break
default:w=null}return w},
gaAz(){var w=this.d,v=A.aLL(w.d),u=A.aR1(w.a),t=this.c
$label0$0:{if(D.hM===t||D.hL===t){w=new B.ad(0,v.b,0,v.d).S(0,new B.ad(0,u.b,0,u.d))
break $label0$0}if(D.dq===t||D.b5===t){w=new B.ad(v.a,0,v.c,0).S(0,new B.ad(u.a,0,u.c,0))
break $label0$0}throw B.i(A.aSP(y.d))}return w},
ga1R(){var w=this.d,v=A.aR1(w.a),u=A.aLL(w.d),t=this.c
$label0$0:{if(D.hM===t||D.hL===t){w=u.gbq()+u.gbv()+(v.gbq()+v.gbv())
break $label0$0}if(D.dq===t||D.b5===t){w=u.gcT()+v.gcT()
break $label0$0}throw B.i(A.aSP(y.d))}return w},
axY(d,e,f,g){var w,v,u,t,s,r,q,p=this,o=p.ghS().c.d
if(o==null)o=$.iQ().De(d,f-e)
w=p.c
v=w!==D.dq
if((!v||w===D.b5)&&x.z.b(p.d)){u=x.z.a(p.d)
if(u.ch.length===0)return B.b([],x.g)
t=A.aLg(u,d)
s=new B.cy(t,B.D(t).h("cy<1>")).gdq().dV(0,new A.aoV(u),x.i).c_(0)}else{r=$.aKA()
p.ghS()
p.ghS()
w=!v||w===D.b5
v=p.d
q=r.BO(w?v.w:v.z,o,f,!0,e,!0)
v=B.cz(q,new A.aoW(p,f,e,d),q.$ti.h("p.E"),x.i)
s=B.v(v,B.l(v).h("p.E"))}w=B.D(s).h("z<1,kq>")
w=B.v(new B.z(s,new A.aoX(p,e,f,o,g,d),w),w.h("X.E"))
return w},
I(d){var w,v,u,t,s,r,q,p,o,n,m,l,k=this,j=null,i=k.ghS()
if(!(i.b!=null&&i.a!==0)){i=k.ghS().c
i=!(i.a&&i.c!==0)}else i=!1
if(i)return B.aB(j,j,C.k,j,j,j,j,j,j,j,j,j,j,j)
i=k.c
w=i===D.dq
v=!w
u=!v||i===D.b5
t=k.e
s=u?t.a:t.b
u=k.geT()
t=!v||i===D.b5?C.a6:C.aJ
r=B.b([],x.p)
if((i===D.hL||w)&&k.ghS().b!=null)r.push(new A.HS(k.ghS(),i,s,j))
if(k.ghS().c.a){w=!v||i===D.b5?s:k.ghS().c.c
q=!v||i===D.b5?k.ghS().c.c:s
p=k.gaAz()
o=!v||i===D.b5?C.aJ:C.a6
k.ga1R()
n=k.ga1R()
m=!v||i===D.b5
l=k.d
m=m?l.f:l.x
v=!v||i===D.b5?l.r:l.y
r.push(B.aB(j,A.b69(new A.a5o(),o,k.axY(s-n,m,v,i)),C.k,j,j,j,j,q,j,p,j,j,j,w))}if((i===D.hM||i===D.b5)&&k.ghS().b!=null)r.push(new A.HS(k.ghS(),i,s,j))
return new B.du(u,j,j,B.b2y(r,C.B,t,j,C.l,C.aL,0,j,j,C.e3),j)}}
A.HS.prototype={
garl(){var w=3
switch(this.d.a){case 2:break
case 0:break
case 1:w=0
break
case 3:w=0
break
default:w=null}return w},
I(d){var w=this,v=w.d,u=v!==D.dq,t=!u||v===D.b5?w.e:w.c.a
v=!u||v===D.b5?w.c.a:w.e
return B.cH(B.eO(new A.FT(w.garl(),w.c.b,null),null,null),v,t)}}
A.NK.prototype={
gbA(){return[this.a,this.b]}}
A.PI.prototype={
gbA(){return[this.a,this.b]}}
A.wP.prototype={
gbA(){return[!0,this.b,this.c,this.d]}}
A.D5.prototype={
gXO(d){var w=this
return w.a||w.b||w.c||w.d},
gbA(){var w=this
return[w.a,w.b,w.c,w.d]}}
A.NO.prototype={}
A.aav.prototype={
H(){return"FLHorizontalAlignment."+this.b}}
A.VV.prototype={}
A.XR.prototype={}
A.XS.prototype={}
A.XZ.prototype={}
A.Bu.prototype={
eJ(d,e,f){}}
A.q3.prototype={}
A.dQ.prototype={
gbN(){return null},
ga05(){var w,v=this
B.aY()
B.aY()
B.aY()
w=v instanceof A.wO
if(w)return!0
return!(v instanceof A.D8)&&!(v instanceof A.D7)&&!(v instanceof A.D9)&&!(v instanceof A.D6)&&!w&&!(v instanceof A.Da)}}
A.PM.prototype={
gbN(){return this.a.b}}
A.PN.prototype={
gbN(){return this.a.b}}
A.PO.prototype={
gbN(){return this.a.b}}
A.D7.prototype={}
A.D8.prototype={}
A.PR.prototype={
gbN(){return this.a.b}}
A.Da.prototype={}
A.wO.prototype={
gbN(){return this.a.b}}
A.PL.prototype={
gbN(){return this.a.b}}
A.PK.prototype={
gbN(){return this.a.b}}
A.D6.prototype={
gbN(){return this.a.b}}
A.PP.prototype={
gbN(){return this.a.gbN()}}
A.PQ.prototype={
gbN(){return this.a.gbN()}}
A.D9.prototype={
gbN(){return this.a.gbN()}}
A.us.prototype={
Mk(d){this.T=d.b
this.W=d.c
this.a7=d.d},
a_D(){var w=this,v=null,u=w.ak=B.aMy(v,v)
u.ay=new A.akT(w)
u.ch=new A.akU(w)
u.CW=new A.akV(w)
u.cy=new A.akW(w)
u.cx=new A.akX(w)
u=w.an=B.U9(v,-1,v)
u.v=new A.akY(w)
u.R=new A.akZ(w)
u.T=new A.al_(w)
u=w.aS=B.QY(v,w.a7,v)
u.p3=new A.al0(w)
u.p4=new A.al1(w)
u.RG=new A.al2(w)},
br(){var w=x.k.a(B.w.prototype.ga_.call(this))
this.fy=new B.G(w.b,w.d)},
cp(d){return new B.G(d.b,d.d)},
jk(d){return!0},
k8(d,e){var w,v=this
if(v.T==null)return
if(x.Y.b(d)){w=v.aS
w===$&&B.a()
w.uX(d)
w=v.an
w===$&&B.a()
w.uX(d)
w=v.ak
w===$&&B.a()
w.uX(d)}else if(x.X.b(d))v.hO(new A.PQ(d))},
gLq(){return new A.al3(this)},
gLr(){return new A.al4(this)},
hO(d){var w,v,u,t=this
if(t.T==null)return
w=d.gbN()
v=w!=null?t.Na(w):null
t.T.$2(d,v)
u=t.W
if(u==null)t.R=C.bZ
else t.R=u.$2(d,v)},
gJc(){return this.R},
gD8(){var w=this.a9
w===$&&B.a()
return w},
ao(d){this.dC(d)
this.a9=!0},
ag(){this.a9=!1
this.dD()},
$iim:1}
A.aed.prototype={
H(){return"LabelDirection."+this.b}}
A.PJ.prototype={
gbA(){var w=this
return[!1,w.b,w.c,w.d,w.e]}}
A.XW.prototype={}
A.O4.prototype={
as4(d){this.a.a.clipRect(B.cW(d),$.lf()[1],!0)
return null},
Zz(d,e){d.aA(this.a,e)},
JG(d,e,f,g,h){var w,v,u,t,s=this.a,r=s.a
J.an(r.save())
w=f.a
v=h.a/2
u=f.b
t=h.b/2
r.translate(g.a+w+v,g.b+u+t)
$.iQ()
s.M3(d*0.017453292519943295)
r.translate(-w-v,-u-t)
e.$0()
r.restore()},
vB(d,e,f,g){var w=B.cq($.aa().w)
w.az(new B.hb(d.a,d.b))
w.az(new B.cl(e.a,e.b))
this.a.iB(A.a8_(w,g),f)}}
A.Od.prototype={}
A.asK.prototype={
Aj(d,e){var w=d.a,v=e*0.017453292519943295,u=Math.sin(v),t=d.b,s=Math.cos(v)
return new B.h((w-(Math.abs(w*Math.cos(v))+Math.abs(t*Math.sin(v))))/2,(t-(Math.abs(w*u)+Math.abs(t*s)))/2)},
aym(d,e){var w,v,u,t,s
if(d==null)return null
w=d.a
v=e/2
if(w.a>v||w.b>v)w=new B.az(v,v)
u=d.b
if(u.a>v||u.b>v)u=new B.az(v,v)
t=d.c
if(t.a>v||t.b>v)t=new B.az(v,v)
s=d.d
return new B.ch(w,u,t,s.a>v||s.b>v?new B.az(v,v):s)},
ayn(d,e){var w,v
if(d==null)return D.EK
w=d.b
v=e/2
return d.at7(w>v?v:w)},
De(d,e){var w,v=Math.max(C.d.fu(d,40),1)
if(e===0)return 1
w=e/v
if(v<=2)return w
return this.aAo(w)},
aAo(d){if(d<1)return this.anf(d)
return this.UL(d)},
anf(d){var w,v,u,t,s,r,q
if(d<0.000001)return d
w=C.d.k(d)
v=w.length
u=v-2
for(t=0,s=2;s<=v;++s){if(w[s]!=="0")break;++t}r=u-t
if(r>2)u-=r-2
q=Math.pow(10,u)
return this.UL(d*q)/q},
UL(d){var w,v=C.e.k(C.d.cu(d)).length-1
d/=Math.pow(10,v)
w=d>=10?C.d.aB(d)/10:d
if(w>=7.6)return 10*C.d.cu(Math.pow(10,v))
else if(w>=2.6)return 5*C.d.cu(Math.pow(10,v))
else if(w>=1.6)return 2*C.d.cu(Math.pow(10,v))
else return C.d.cu(Math.pow(10,v))},
a2W(d){if(d>=1)return 1
else if(d>=0.1)return 2
else if(d>=0.01)return 3
else if(d>=0.001)return 4
else if(d>=0.0001)return 5
else if(d>=0.00001)return 6
else if(d>=0.000001)return 7
else if(d>=1e-7)return 8
else if(d>=1e-8)return 9
else if(d>=1e-9)return 10
return 1},
Ne(d,e){var w,v,u=d.al(x.D)
if(u==null)u=C.lm
w=e.a?u.w.bw(e):e
v=B.c3(d,C.kn)
v=v==null?null:v.ay
return v===!0?w.bw(C.dZ):w},
a2R(d,e,f,g){var w=C.d.bt(g-d,f)
if(Math.abs(e-d)<=w)return d
if(w===0)return d
return d+w}}
A.auM.prototype={
H(){return"_CardVariant."+this.b}}
A.O6.prototype={
I(d){var w,v,u,t,s,r,q,p,o=null
d.al(x.r)
w=B.a0(d).x1
B.a0(d)
switch(0){case 0:v=new A.auL(d,C.k,o,o,o,1,C.qu,o)
break}u=v
v=w.f
if(v==null){v=u.f
v.toString}t=w.b
if(t==null)t=u.gbK()
s=w.c
if(s==null)s=u.gbg()
r=w.d
if(r==null)r=u.gbB()
q=w.e
if(q==null){q=u.e
q.toString}p=w.r
if(p==null)p=u.gbP()
return B.c0(o,o,new B.ay(v,B.j3(!1,C.S,!0,o,B.c0(o,o,this.Q,!1,o,!1,o,!1,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o),this.x,t,q,o,s,p,r,o,C.eG),o),!0,o,!1,o,!1,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o,o)}}
A.auL.prototype={
gPX(){var w,v=this,u=v.x
if(u===$){w=B.a0(v.w)
v.x!==$&&B.aA()
u=v.x=w.ax}return u},
gbK(){var w=this.gPX(),v=w.p3
return v==null?w.k2:v},
gbg(){var w=this.gPX().x1
return w==null?C.m:w},
gbB(){return C.w},
gbP(){return D.UH}}
A.FF.prototype={
sazG(d){if(this.v===d)return
this.v=d
this.a4()},
be(d){var w=this.p$
if(w==null)return 0
return(this.v&1)===1?w.ai(C.aZ,d,w.gbL()):w.ai(C.aI,d,w.gbC())},
bb(d){var w=this.p$
if(w==null)return 0
return(this.v&1)===1?w.ai(C.be,d,w.gbR()):w.ai(C.aq,d,w.gbm())},
bd(d){var w=this.p$
if(w==null)return 0
return(this.v&1)===1?w.ai(C.aI,d,w.gbC()):w.ai(C.aZ,d,w.gbL())},
ba(d){var w=this.p$
if(w==null)return 0
return(this.v&1)===1?w.ai(C.aq,d,w.gbm()):w.ai(C.be,d,w.gbR())},
cp(d){var w,v,u=this.p$
if(u==null)return new B.G(B.H(0,d.a,d.b),B.H(0,d.c,d.d))
w=(this.v&1)===1?d.gBm():d
v=u.ai(C.Q,w,u.gci())
return(this.v&1)===1?new B.G(v.b,v.a):v},
br(){var w,v,u=this
u.T=null
w=u.p$
if(w!=null){v=x.k
w.c7((u.v&1)===1?v.a(B.w.prototype.ga_.call(u)).gBm():v.a(B.w.prototype.ga_.call(u)),!0)
w=u.v
v=u.p$
u.fy=(w&1)===1?new B.G(v.gu().b,u.p$.gu().a):v.gu()
w=new B.b9(new Float64Array(16))
w.dB()
w.dz(u.gu().a/2,u.gu().b/2,0,1)
w.M4(1.5707963267948966*C.e.bt(u.v,4))
w.dz(-u.p$.gu().a/2,-u.p$.gu().b/2,0,1)
u.T=w}else{w=x.k.a(B.w.prototype.ga_.call(u))
u.fy=new B.G(B.H(0,w.a,w.b),B.H(0,w.c,w.d))}},
ct(d,e){var w=this
if(w.p$==null||w.T==null)return!1
return d.v_(new A.alC(w),e,w.T)},
ane(d,e){var w=this.p$
w.toString
d.cW(w,e)},
aA(d,e){var w,v,u=this,t=u.W
if(u.p$!=null){w=u.cx
w===$&&B.a()
v=u.T
v.toString
t.sap(d.rW(w,e,v,u.gand(),t.a))}else t.sap(null)},
m(){this.W.sap(null)
this.ex()},
cO(d,e){var w=this.T
if(w!=null)e.dX(w)
this.a5M(d,e)}}
A.a06.prototype={
ao(d){var w
this.dC(d)
w=this.p$
if(w!=null)w.ao(d)},
ag(){this.dD()
var w=this.p$
if(w!=null)w.ag()}}
A.FT.prototype={
aE(d){var w=new A.FF(this.e,B.ag(x.K),null,new B.aM(),B.ag(x.v))
w.aD()
w.saV(null)
return w},
aL(d,e){e.sazG(this.e)}}
A.O8.prototype={
I(d){var w,v,u=this,t=null,s=B.bA(d,C.cz,x.w).w,r=B.a0(d).ax,q=B.a0(d).ok,p=u.f,o=u.e,n=B.cH(o,p,t)
n=new B.hJ(s.a.a<760?B.mf(B.cH(o,p,780),t,t,t,t,C.aJ):n,t)
s=u.x
if(s!=null&&C.b.au(s).length!==0)n=B.c0(t,t,n,!0,t,!1,t,!1,t,t,t,t,t,t,s,t,t,t,t,t,t,t,t,t,t,t,t,t,t,t,t,t,t,t)
s=B.aB(t,t,C.k,t,t,new B.av(r.b,t,t,B.aE(999),t,t,C.r),t,10,t,t,t,t,t,10)
p=q.r
p=p==null?t:p.Ax(r.k3,20,C.z)
o=x.p
p=B.b([s,C.cu,B.cc(B.Y(u.c,t,t,t,t,p,t,t))],o)
s=u.r
if(s!=null&&s.length!==0){w=B.aE(999)
v=q.ax
p.push(B.aB(t,B.Y(s,t,t,t,t,v==null?t:v.fT(C.dx,C.z),t,t),C.k,t,t,new B.av(C.pZ,t,t,w,t,t,C.r),t,t,t,t,D.Lh,t,t,t))}s=B.b([B.c9(p,C.B,C.l,C.o,0)],o)
p=q.z
if(p==null)p=t
else{w=r.rx
p=p.vj(w==null?r.k3:w,13.5)}C.c.O(s,B.b([C.cv,B.Y(u.d,t,t,t,t,p,t,t)],o))
s.push(D.WI)
s.push(n)
p=u.w
if(p!=null)C.c.O(s,B.b([C.U,p],o))
return A.wb(new B.ay(D.qt,B.aI(s,C.p,C.l,C.o),t),C.az)}}
A.BN.prototype={
H(){return"ChartLegendMarker."+this.b}}
A.cL.prototype={}
A.iT.prototype={
I(d){var w,v,u=this.c
if(u.length===0)return C.a2
w=B.a0(d).ok.Q
w=w==null?null:w.Ax(C.ai,12,C.ao)
v=w
if(v==null)v=D.D9
w=B.D(u).h("z<1,vu>")
u=B.v(new B.z(u,new A.a6E(v),w),w.h("X.E"))
return B.bY(C.F,u,C.N,8,10)}}
A.vu.prototype={
I(d){var w=null,v=this.c
return new B.dp(C.kS,B.c9(B.b([new A.YR(v,w),C.nG,new B.ig(1,C.co,B.Y(v.a,w,C.bc,w,w,this.d,w,w),w)],x.p),C.B,C.l,C.aL,0),w)}}
A.YR.prototype={
I(d){var w=null,v=this.c
switch(v.c.a){case 2:return B.aB(w,w,C.k,w,w,new B.av(v.b,w,w,B.aE(999),w,w,C.r),w,2,w,w,w,w,w,18)
case 1:return B.aB(w,w,C.k,w,w,new B.av(v.b,w,w,B.aE(3),w,w,C.r),w,10,w,w,w,w,w,10)
case 0:return B.aB(w,w,C.k,w,w,new B.av(v.b,w,w,w,w,w,C.bO),w,10,w,w,w,w,w,10)}}}
A.uS.prototype={
I(d){var w=null,v=this.d
if(v==null)v=1/0
return B.aB(w,w,C.k,w,w,new B.av(C.aN,w,w,this.e,w,w,C.r),w,this.c,w,w,w,w,w,v)}}
A.hN.prototype={
I(d){return A.aMR(B.aE(999),this.d,this.c)}}
A.mg.prototype={
I(d){return A.aMR(B.aE(999),this.d,this.c)}}
A.jA.prototype={
I(d){var w,v,u,t=this,s=null,r=t.w,q=x.l,p=J.lJ(r,q)
for(w=0;w<r;++w)p[w]=D.X_
r=t.x
v=J.lJ(r,q)
for(w=0;w<r;++w)v[w]=D.WU
q=x.p
u=B.b([D.WM,new B.dp(new B.a4(0,220,0,1/0),new A.hN(220,16,s),s)],q)
if(t.r)u.push(D.WY)
u=B.b([B.bY(C.F,u,C.di,8,8)],q)
C.c.O(u,B.b([C.ab,new A.hN(160,12,s)],q))
if(p.length!==0)C.c.O(u,B.b([C.U,B.bY(C.F,p,C.N,8,8)],q))
u.push(C.U)
u.push(A.aMR(B.aE(12),t.c,s))
if(v.length!==0)C.c.O(u,B.b([C.U,B.bY(C.F,v,C.N,8,10)],q))
return A.wb(new B.ay(D.qt,B.aI(u,C.p,C.l,C.o),s),C.az)}}
var z=a.updateTypes(["m(m)","~(f,c1)","~(@)","hx(kq)","e(kq)","hx(aJ<f,m>)","hx(m)","kq(hx)","m(c1)","~(kP,h)","vu(cL)","f(f,t?)","e(m,ee)","x(m)","fN(m)","jP(jP,jP,m)","k8(k8,k8,m)","ij(ij,ij,m)","iz(iz,iz,m)","k(ij)","k(iz)","f(f,f,m)"])
A.aKs.prototype={
$1(d){return A.aOz(this.a,d)},
$S:8}
A.aI_.prototype={
$2(d,e){return J.I(d)-J.I(e)},
$S:256}
A.aI0.prototype={
$1(d){var w=this.a,v=w.a,u=w.b
u.toString
w.a=(v^A.aNO(v,[d,x.f.a(u).i(0,d)]))>>>0},
$S:13}
A.aI1.prototype={
$2(d,e){return J.I(d)-J.I(e)},
$S:256}
A.aKe.prototype={
$1(d){return J.T(d)},
$S:151}
A.a5n.prototype={
$1(d){return 0},
$S:686}
A.a5m.prototype={
$2(d,e){return B.jg(C.bX,this.a.a4m(e),C.L,C.bA,null)},
$S:141}
A.aoT.prototype={
$1(d){return d.a},
$S:z+3}
A.aoU.prototype={
$1(d){return d.b},
$S:z+4}
A.aoV.prototype={
$1(d){return new A.hx(this.a.ch[d.a].a,d.b)},
$S:z+5}
A.aoW.prototype={
$1(d){var w=this,v=w.c,u=w.b-v,t=u>0?(d-v)/u:0
v=w.a.c
if(!(v===D.dq||v===D.b5))t=1-t
return new A.hx(d,t*w.d)},
$S:z+6}
A.aoX.prototype={
$1(d){var w,v,u,t,s=this,r=s.a,q=r.ghS(),p=d.a
r.ghS()
r=$.iQ()
w=p<0
v=w?Math.abs(p):p
if(v>=1e9){u=C.d.K(v/1e9,1)
t="B"}else if(v>=1e6){u=C.d.K(v/1e6,1)
t="M"}else if(v>=1000){u=C.d.K(v/1000,1)
t="K"}else{u=C.d.K(v,r.a2W(Math.abs(s.b-s.c)))
t=""}if(C.b.iC(u,".0"))u=C.b.a5(u,0,u.length-2)
if(w)u="-"+u
if(u==="-0")u="0"
return new A.kq(d,q.c.b.$2(p,new A.ee(u+t,s.e)))},
$S:z+7}
A.akT.prototype={
$1(d){this.a.hO(new A.PM(d))},
$S:91}
A.akU.prototype={
$1(d){this.a.hO(new A.PN(d))},
$S:43}
A.akV.prototype={
$1(d){this.a.hO(new A.PO(d))},
$S:18}
A.akW.prototype={
$0(){this.a.hO(D.FX)},
$S:0}
A.akX.prototype={
$1(d){this.a.hO(new A.D8())},
$S:31}
A.akY.prototype={
$1(d){this.a.hO(new A.PR(d))},
$S:36}
A.akZ.prototype={
$0(){this.a.hO(D.FY)},
$S:0}
A.al_.prototype={
$1(d){this.a.hO(new A.wO(d))},
$S:65}
A.al0.prototype={
$1(d){this.a.hO(new A.PL(d))},
$S:127}
A.al1.prototype={
$1(d){this.a.hO(new A.PK(d))},
$S:112}
A.al2.prototype={
$1(d){return this.a.hO(new A.D6(d))},
$S:113}
A.al3.prototype={
$1(d){return this.a.hO(new A.PP(d))},
$S:55}
A.al4.prototype={
$1(d){return this.a.hO(new A.D9(d))},
$S:46}
A.a5v.prototype={
$1(d){return d.gd9()},
$S:z+8}
A.a5w.prototype={
$2(d,e){return d+e},
$S:34}
A.a5z.prototype={
$0(){var w={},v=this.b.ch,u=v.length
w.a=0
new B.cy(v,B.D(v).h("cy<1>")).aq(0,new A.a5A(w,this.a/(u+1),this.c))},
$S:0}
A.a5A.prototype={
$2(d,e){var w=this.a,v=w.a+this.b
w.a=v
v=w.a=v+e.gd9()/2
this.c[d]=v
w.a=v+e.gd9()/2},
$S:z+1}
A.a5x.prototype={
$2(d,e){var w=this.a,v=w.a=w.a+e.gd9()/2,u=d!==0?w.a=v+this.b:v
this.c[d]=u
w.a=u+e.gd9()/2},
$S:z+1}
A.a5y.prototype={
$2(d,e){var w=this.a,v=this.b,u=w.a+v
w.a=u
u=w.a=u+e.gd9()/2
this.c[d]=u
u+=e.gd9()/2
w.a=u
w.a=u+v},
$S:z+1}
A.a80.prototype={
$1(d){return d},
$S:142}
A.alC.prototype={
$2(d,e){return this.a.p$.c6(d,e)},
$S:12}
A.a6E.prototype={
$1(d){return new A.vu(d,this.a,null)},
$S:z+10};(function aliases(){var w=A.w3.prototype
w.O_=w.eJ
w.a4C=w.aua
w.a4D=w.Zs
w=A.HR.prototype
w.a6Q=w.m
w=A.Bu.prototype
w.O0=w.eJ
w=A.us.prototype
w.OC=w.Mk})();(function installTearOffs(){var w=a._static_2,v=a._static_1,u=a.installStaticTearOff,t=a._instance_1u,s=a._instance_2u
w(A,"bd7","aNO",11)
w(A,"aO6","bcW",12)
v(A,"i1","beq",13)
v(A,"rm","bcZ",14)
u(A,"bcd",3,null,["$3"],["b3o"],15,0)
u(A,"bcf",3,null,["$3"],["b7P"],16,0)
u(A,"bcc",3,null,["$3"],["b3n"],17,0)
u(A,"bce",3,null,["$3"],["b7O"],18,0)
v(A,"bk0","b3m",19)
v(A,"bk1","b7N",20)
t(A.KQ.prototype,"gRO","aeC",2)
var r
t(r=A.FF.prototype,"gbC","be",0)
t(r,"gbm","bb",0)
t(r,"gbL","bd",0)
t(r,"gbR","ba",0)
s(r,"gand","ane",9)
u(A,"Mv",3,null,["$3"],["bdO"],21,0)})();(function inheritance(){var w=a.mixin,v=a.mixinHard,u=a.inherit,t=a.inheritMany
u(A.Sa,B.c7)
t(B.t,[A.at,A.VV,A.ee,A.a17,A.a16,A.VF,A.XY,A.bV,A.XV,A.XX,A.a_z,A.Yq,A.a2H,A.XW,A.XJ,A.a5l,A.Bu,A.aA6,A.a5o,A.VC,A.kq,A.XR,A.XZ,A.XS,A.NO,A.q3,A.dQ,A.O4,A.Od,A.asK,A.cL])
t(B.h0,[A.aKs,A.aI0,A.aKe,A.a5n,A.aoT,A.aoU,A.aoV,A.aoW,A.aoX,A.akT,A.akU,A.akV,A.akX,A.akY,A.al_,A.al0,A.al1,A.al2,A.al3,A.al4,A.a5v,A.a80,A.a6E])
t(B.jC,[A.aI_,A.aI1,A.a5m,A.a5w,A.a5A,A.a5x,A.a5y,A.alC])
t(B.my,[A.NA,A.w5,A.aav,A.aed,A.auM,A.BN])
u(A.NK,A.VV)
u(A.VB,A.NK)
u(A.Bl,A.VB)
u(A.ed,A.a17)
u(A.Tz,A.a16)
u(A.e8,A.VF)
u(A.iW,A.XY)
u(A.jK,A.XV)
u(A.fN,A.XX)
u(A.Fd,A.a_z)
u(A.jP,A.Yq)
u(A.k8,A.a2H)
t(A.fN,[A.Yp,A.a2G])
u(A.ij,A.Yp)
u(A.iz,A.a2G)
u(A.PJ,A.XW)
t(A.PJ,[A.Yo,A.a2F])
u(A.Qi,A.Yo)
u(A.US,A.a2F)
u(A.D0,A.XJ)
u(A.w3,A.Bu)
t(B.ak,[A.Bm,A.uR,A.HS,A.O6,A.O8,A.iT,A.vu,A.YR,A.uS,A.hN,A.mg,A.jA])
u(A.Gt,B.a1)
u(A.KQ,B.ac)
u(A.TA,B.en)
t(B.F,[A.VD,A.us,A.a06])
u(A.VE,A.VD)
u(A.HR,A.VE)
u(A.Nr,A.HR)
u(A.hx,A.VC)
u(A.PI,A.XR)
u(A.wP,A.XZ)
u(A.D5,A.XS)
t(A.dQ,[A.PM,A.PN,A.PO,A.D7,A.D8,A.PR,A.Da,A.wO,A.PL,A.PK,A.D6,A.PP,A.PQ,A.D9])
t(B.jB,[A.akW,A.akZ,A.a5z])
u(A.auL,B.rF)
u(A.FF,A.a06)
u(A.FT,B.aU)
w(A.VB,A.at)
w(A.VF,A.at)
w(A.XJ,A.at)
w(A.XV,A.at)
w(A.XX,A.at)
w(A.XY,A.at)
w(A.Yp,A.at)
w(A.Yo,A.at)
w(A.Yq,A.at)
w(A.a_z,A.at)
w(A.a16,A.at)
w(A.a17,A.at)
w(A.a2G,A.at)
w(A.a2F,A.at)
w(A.a2H,A.at)
w(A.VC,A.at)
v(A.VD,B.al)
w(A.VE,B.dE)
v(A.HR,B.OV)
w(A.VV,A.at)
w(A.XR,A.at)
w(A.XS,A.at)
w(A.XZ,A.at)
w(A.XW,A.at)
v(A.a06,B.aL)})()
B.rb(b.typeUniverse,JSON.parse('{"Sa":{"c7":[]},"jw":{"at":[]},"c1":{"at":[]},"fN":{"at":[]},"jP":{"at":[]},"k8":{"at":[]},"ij":{"at":[]},"iz":{"at":[]},"nr":{"at":[]},"Bl":{"at":[]},"ed":{"at":[]},"Tz":{"at":[]},"e8":{"at":[]},"iW":{"at":[]},"jK":{"at":[]},"Fd":{"at":[]},"Qi":{"at":[]},"US":{"at":[]},"D0":{"at":[]},"Bm":{"ak":[],"e":[]},"Gt":{"a1":[],"e":[]},"KQ":{"ac":["Gt"]},"hx":{"at":[]},"TA":{"en":[],"ap":[],"e":[]},"Nr":{"dE":["F","ez"],"F":[],"al":["F","ez"],"w":[],"ao":[],"al.1":"ez","dE.1":"ez","al.0":"F"},"uR":{"ak":[],"e":[]},"HS":{"ak":[],"e":[]},"NK":{"at":[]},"PI":{"at":[]},"wP":{"at":[]},"D5":{"at":[]},"PM":{"dQ":[]},"PN":{"dQ":[]},"PO":{"dQ":[]},"D7":{"dQ":[]},"D8":{"dQ":[]},"PR":{"dQ":[]},"Da":{"dQ":[]},"wO":{"dQ":[]},"PL":{"dQ":[]},"PK":{"dQ":[]},"D6":{"dQ":[]},"PP":{"dQ":[]},"PQ":{"dQ":[]},"D9":{"dQ":[]},"us":{"F":[],"w":[],"im":[],"ao":[]},"PJ":{"at":[]},"O6":{"ak":[],"e":[]},"FF":{"F":[],"aL":["F"],"w":[],"ao":[]},"FT":{"aU":[],"ap":[],"e":[]},"O8":{"ak":[],"e":[]},"vu":{"ak":[],"e":[]},"iT":{"ak":[],"e":[]},"YR":{"ak":[],"e":[]},"uS":{"ak":[],"e":[]},"hN":{"ak":[],"e":[]},"mg":{"ak":[],"e":[]},"jA":{"ak":[],"e":[]},"b0J":{"b5":[],"aR":[],"e":[]}}'))
B.aVc(b.typeUniverse,JSON.parse('{"w3":1,"wP":1,"Bu":1,"us":1}'))
var y={d:"None of the patterns in the switch expression the matched input value. See https://github.com/dart-lang/language/issues/3488 for details."}
var x=(function rtii(){var w=B.a8
return{i:w("hx"),z:w("jw"),k:w("a4"),r:w("b0J"),C:w("Od<m>"),I:w("pd"),v:w("dX"),D:w("rW"),E:w("at"),L:w("ez"),m:w("dl<f,q>"),O:w("ij"),U:w("jP"),N:w("p<@>"),g:w("o<kq>"),B:w("o<a8H>"),p:w("o<e>"),F:w("bo<ac<a1>>"),f:w("a2<@,@>"),w:w("ha"),Y:w("m4"),X:w("m5"),Z:w("br<@>"),G:w("oe"),K:w("kZ"),R:w("iz"),n:w("k8"),l:w("e"),h:w("fW<m>"),V:w("m"),A:w("@"),S:w("f")}})();(function constants(){var w=a.makeConstList
D.hL=new A.w5(0,"left")
D.dq=new A.w5(1,"top")
D.hM=new A.w5(2,"right")
D.b5=new A.w5(3,"bottom")
D.VE=new A.ed(!1,A.aO6(),22,null,!0,!0)
D.b6=new A.e8(16,null,D.VE,!0)
D.En=new A.NA(3,"spaceEvenly")
D.kQ=new A.NA(4,"spaceAround")
D.EK=new B.bm(C.m,0,C.D,-1)
D.FX=new A.D7()
D.FY=new A.Da()
D.a6m=new A.Tz()
D.bo=new B.q(1,0.9372549019607843,0.26666666666666666,0.26666666666666666,C.f)
D.b_=new A.BN(0,"dot")
D.ee=new A.BN(1,"square")
D.kX=new A.BN(2,"line")
D.fL=new B.ad(16,8,16,8)
D.qt=new B.ad(20,18,20,20)
D.Lh=new B.ad(9,4,9,4)
D.Ps=w([],B.a8("o<ij>"))
D.Pt=w([],B.a8("o<iz>"))
D.fQ=new A.D0(D.Ps,D.Pt,!0)
D.mf=new A.aav(0,"center")
D.mg=new A.D5(!1,!1,!1,!1)
D.a6t=new A.jK(!0,!0,null,A.rm(),A.i1(),!0,null,A.rm(),A.i1())
D.Ir=new B.q(1,0.9254901960784314,0.9372549019607843,0.9450980392156862,C.f)
D.Ib=new B.q(1,0.8117647058823529,0.8470588235294118,0.8627450980392157,C.f)
D.IA=new B.q(1,0.6901960784313725,0.7450980392156863,0.7725490196078432,C.f)
D.Iw=new B.q(1,0.5647058823529412,0.6431372549019608,0.6823529411764706,C.f)
D.HT=new B.q(1,0.47058823529411764,0.5647058823529412,0.611764705882353,C.f)
D.HS=new B.q(1,0.3764705882352941,0.49019607843137253,0.5450980392156862,C.f)
D.IS=new B.q(1,0.32941176470588235,0.43137254901960786,0.47843137254901963,C.f)
D.Il=new B.q(1,0.27058823529411763,0.35294117647058826,0.39215686274509803,C.f)
D.IV=new B.q(1,0.21568627450980393,0.2784313725490196,0.30980392156862746,C.f)
D.IO=new B.q(1,0.14901960784313725,0.19607843137254902,0.2196078431372549,C.f)
D.RU=new B.dl([50,D.Ir,100,D.Ib,200,D.IA,300,D.Iw,400,D.HT,500,D.HS,600,D.IS,700,D.Il,800,D.IV,900,D.IO],x.m)
D.bu=new B.tS(D.RU,1,0.3764705882352941,0.49019607843137253,0.5450980392156862,C.f)
D.rw=w([8,4],B.a8("o<f>"))
D.Lt=new A.fN(D.bu,null,0.4,D.rw)
D.d5=new A.bV(0/0,0/0)
D.VD=new A.ed(!0,A.aO6(),44,null,!0,!0)
D.oL=new A.e8(16,null,D.VD,!0)
D.VF=new A.ed(!0,A.aO6(),30,null,!0,!0)
D.oM=new A.e8(16,null,D.VF,!0)
D.a6w=new A.aed(0,"horizontal")
D.CD=new A.mg(90,24,null)
D.jy=new B.az(12,12)
D.oQ=new B.ch(D.jy,D.jy,D.jy,D.jy)
D.a6x=w([],x.g)
D.J_=new B.q(1,0.8784313725490196,0.9686274509803922,0.9803921568627451,C.f)
D.J5=new B.q(1,0.6980392156862745,0.9215686274509803,0.9490196078431372,C.f)
D.HX=new B.q(1,0.5019607843137255,0.8705882352941177,0.9176470588235294,C.f)
D.Io=new B.q(1,0.30196078431372547,0.8156862745098039,0.8823529411764706,C.f)
D.Iy=new B.q(1,0.14901960784313725,0.7764705882352941,0.8549019607843137,C.f)
D.Jf=new B.q(1,0,0.7372549019607844,0.8313725490196079,C.f)
D.HI=new B.q(1,0,0.6745098039215687,0.7568627450980392,C.f)
D.Iq=new B.q(1,0,0.592156862745098,0.6549019607843137,C.f)
D.Iz=new B.q(1,0,0.5137254901960784,0.5607843137254902,C.f)
D.IP=new B.q(1,0,0.3764705882352941,0.39215686274509803,C.f)
D.RV=new B.dl([50,D.J_,100,D.J5,200,D.HX,300,D.Io,400,D.Iy,500,D.Jf,600,D.HI,700,D.Iq,800,D.Iz,900,D.IP],x.m)
D.xM=new B.tS(D.RV,1,0,0.7372549019607844,0.8313725490196079,C.f)
D.Pv=w([],B.a8("o<jP>"))
D.Pw=w([],B.a8("o<k8>"))
D.hc=new A.Fd(D.Pv,D.Pw)
D.UH=new B.cV(D.oQ,C.q)
D.WI=new B.cG(null,18,null,null)
D.jE=new B.az(999,999)
D.EH=new B.ch(D.jE,D.jE,D.jE,D.jE)
D.WM=new A.uS(10,10,D.EH,null)
D.WU=new A.hN(90,12,null)
D.WY=new A.mg(70,22,null)
D.X_=new A.mg(86,28,null)
D.D9=new B.r(!0,C.ai,null,null,null,null,12,C.ao,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null)
D.a6F=new B.r(!0,C.m,null,null,null,null,14,C.z,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null)
D.a6I=new A.auM(0,"elevated")})();(function staticFields(){$.aQW=null})();(function lazyInitializers(){var w=a.lazyFinal,v=a.lazy
w($,"beW","aKA",()=>new A.a5l())
v($,"bhy","iQ",()=>new A.asK())})()};
(a=>{a["3X5NBWVMuQygPsCQj4MYweeg8Yk="]=a.current})($__dart_deferred_initializers__);