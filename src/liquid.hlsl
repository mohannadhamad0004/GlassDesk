cbuffer Frame : register(b0) {
    float2 size; float scale; float radius;
    float2 light; float strength; float bevel;
    float4 uvMap;
    float useImage; float gloss; float fade; float tiled;
    float liquid; float frost; float tintAmount; float bright;
    float pill; float preview; float clearGlass; float covered;
    float4 glassDye;
};
Texture2D photo : register(t0);
SamplerState linearClamp : register(s0);
float4 vertex(uint id : SV_VertexID) : SV_Position {
    return float4(id==1?3:-1,id==2?-3:1,0,1);
}
float3 sampleAt(float2 p) {
    float2 uv=uvMap.xy+p*uvMap.zw;
    return photo.SampleLevel(linearClamp,tiled>0?frac(uv):uv,0).rgb;
}

// Liquid uses a refractive cap with a quiet, frosted central region.
// The supplied texture is the wallpaper or the generated Studio test scene.
// Never sample the foreground visual containing the icons and type.
float luma(float3 c) { return dot(c, float3(.2126,.7152,.0722)); }
float band(float x, float w) { return exp(-abs(x)/w); }
float3 frostAt(float2 p, float r) {
    float2 a=float2(.61,.23)*r, b=float2(-a.y,a.x);
    float2 x=float2(1.16,0)*r, y=x.yx;
    float3 c=sampleAt(p)*4;
    c+=2*(sampleAt(p+a)+sampleAt(p-a)+sampleAt(p+b)+sampleAt(p-b));
    c+=sampleAt(p+x)+sampleAt(p-x)+sampleAt(p+y)+sampleAt(p-y);
    return c/16;
}
float4 liquidPane(float2 p, float2 n, float d) {
    float aa=saturate(d*scale+.5);
    if(aa==0) return 0;
    float2 delta=(light-p)/scale;
    float spot=exp(-dot(delta,delta)/8800);
    float facing=saturate(dot(n,normalize(delta+.01)));
    float top=dot(n,float2(-.52,-.854));
    float detail=0;
    float2 v=float2(7*scale,0);
    if(useImage>0) {
        float3 dx=sampleAt(p+v)-sampleAt(p-v);
        float3 dy=sampleAt(p+v.yx)-sampleAt(p-v.yx);
        detail=smoothstep(.024,.36,sqrt(dot(dx,dx)+dot(dy,dy)));
    }
    float width=max(1,min(.47*min(size.x,size.y)/scale,bevel*lerp(1.05,.81,detail)));
    float t=1-saturate(d/width);
    float slope=t*t*(2.85-1.85*t);
    float edge=t*t*(3-2*t);
    float3 normal=float3(n*slope,sqrt(max(.0001,1-slope*slope)));
    float3 ray=refract(float3(0,0,-1),normal,1/1.46);
    float2 pos=p+ray.xy/max(.42,-ray.z)*strength*lerp(.88,1.18,detail)*scale;
    float2 uv=uvMap.xy+pos*uvMap.zw;
    float4 glass=0;
    // Maintain live host transmission. The separate preview has no host
    // backdrop, so it renders the complete result over its own test scene.
    if(useImage>0 && (tiled>0 || (all(uv>=0) && all(uv<=1)))) {
        float3 c=frostAt(pos,scale*frost*lerp(1,.13,edge));
        float3 dye=bright>0?float3(.75,.81,.9):float3(.057,.079,.115);
        c=lerp(c,dye,saturate(tintAmount*(1-.58*edge)));
        float across=size.x>size.y?p.x/scale:p.y/scale;
        float lengthD=max(size.x,size.y)/scale;
        float guard=(pill>0?1:smoothstep(lengthD-195,lengthD-130,across))*smoothstep(2,8,d);
        float intensity=max(luma(c),.82*max(c.r,max(c.g,c.b)));
        if(bright>0) c=lerp(c,float3(.98,.98,.99),guard*.76*(1-smoothstep(.25,.79,intensity)));
        else c*=lerp(1,min(1,.36/max(.001,intensity)),guard);
        float transmission=clamp(tintAmount/.27,.22,1.3);
        float a=preview>0?1:lerp((pill>0?.25:.42)*transmission,.84,edge);
        glass=float4(c*a,a);
    }
    // Premultiplied shadow, broad angled softbox reflections, Fresnel rim
    // and an inner return highlight. Visible even on a flat black background.
    float2 st=p/size;
    float z=st.x+.095*st.y-(light.x>0?.035*(light.x/size.x-.5):0);
    float wash=.122*band(z-.18,.077)+.082*band(z-.82,.10);
    float caustic=.13*band(d-3.35,1.75)*saturate(-top+.33);
    float shade=band(d-2.15,1.15)*(.22-.13*top);
    glass=glass*(1-shade)+float4(.009,.017,.035,1)*shade;
    float key=.085+.66*pow(saturate(top),3)+.42*pow(saturate(-top),5)
        +spot*(.33+.65*facing)+.20*(1-detail);
    float hair=band(d-.64,.78);
    float bounce=band(d-width*.34,1.46);
    float glint=hair*key+.20*bounce*edge*(1-saturate(top));
    float shine=gloss*(glint+caustic+.23*edge*key+(.11+.12*spot)*pow(1-st.y,3)
        +wash*(.42+.58*edge)+.045*spot);
    float3 spec=lerp(float3(.74,.89,1),float3(1,.99,.97),saturate(top+spot));
    glass=lerp(glass,float4(spec,1),saturate(shine));
    return glass*aa*fade;
}
// Clear glass draws the wallpaper itself, so it stays bright and sharp instead
// of passing through the blurred, tinted host backdrop. When another window is
// behind the pane, the center returns to the live backdrop.
float3 softAt(float2 p, float r) {
    // Mip levels make a wide blur smooth with only nine samples.
    float w,h;
    photo.GetDimensions(w,h);
    float level=max(0,log2(max(1,r*max(uvMap.z*w,uvMap.w*h))));
    float3 c=0;
    [unroll] for(int y=-1;y<=1;y++) [unroll] for(int x=-1;x<=1;x++) {
        float2 uv=uvMap.xy+(p+float2(x,y)*r)*uvMap.zw;
        c+=photo.SampleLevel(linearClamp,tiled>0?frac(uv):uv,level).rgb*(x==0?2:1)*(y==0?2:1);
    }
    return c/16;
}
float4 clearPane(float2 p, float2 n, float d) {
    float aa=saturate(d*scale+.5);
    if(aa==0) return 0;
    float2 delta=(light-p)/scale;
    float spot=exp(-dot(delta,delta)/9800);
    float top=dot(n,float2(-.5,-.86));
    float up=saturate(top), down=saturate(-top);
    float width=max(1,min(.46*min(size.x,size.y)/scale,bevel*1.3));
    float t=1-saturate(d/width);
    float2 pos=p-n*(t*t*(2.6-1.6*t)*strength*1.25*scale);
    float edge=saturate(t*1.4);
    float4 glass=0;
    if(useImage>0) {
        float r=max(.5,frost*scale);
        float3 c=lerp(softAt(pos,r*.5)*.6+softAt(pos,r*1.7)*.4,sampleAt(pos),edge);
        float grey=dot(c,1.0/3);
        c=saturate(grey+(c-grey)*1.4);
        float peak=max(luma(c),.8*max(c.r,max(c.g,c.b)));
        // Hold back only the parts of the picture that would hide the text.
        if(bright>0) c=lerp(c,1,.52*(1-smoothstep(.30,.85,peak))*smoothstep(0,9,d));
        else c*=lerp(1,min(1,(.46+.30*peak)/max(.001,peak)),smoothstep(0,9,d));
        c=lerp(c,glassDye.rgb,saturate(tintAmount*(bright>0?.95:.72))*(1-.7*t));
        float a=preview>0?1:lerp(1,.34*edge,covered);
        glass=float4(c*a,a);
    }
    float rim=exp(-abs(d-.8)/.62)*(.16+.80*pow(up,1.4)+.50*down*down*down+.45*spot);
    float inner=exp(-abs(d-4.5)/2.6)*(.05+.20*down*down+.12*up*up+.10*spot);
    float sheen=.07*saturate(1-2*p.y/size.y)+.055*spot;
    float shade=exp(-abs(d-2.6)/1.2)*.10*(1-up);
    glass=glass*(1-shade)+float4(.01,.016,.03,1)*shade;
    float shine=saturate(gloss*1.19*(rim+inner+sheen));
    return lerp(glass,float4(.97,.99,1,1),min(.95,shine))*aa*fade;
}
float4 pixel(float4 position : SV_Position) : SV_Target {
    float2 p=position.xy, q=p-.5*size;
    float2 a=abs(q)-.5*size+radius;
    float d=(radius-length(max(a,0))-min(max(a.x,a.y),0))/scale;
    float2 n=max(a.x,a.y)>0?normalize(max(a,0))*sign(q):
        (a.x>a.y?float2(sign(q.x),0):float2(0,sign(q.y)));
    if(clearGlass>0) return clearPane(p,n,d);
    if(liquid>0) return liquidPane(p,n,d);
    if(d < -1 || d>bevel+3) return 0;
    float2 delta=(p-light)/scale;
    float spot=exp(-dot(delta,delta)/6400);
    float top=dot(n,float2(-.54,-.842));
    float key=.16+.66*pow(saturate(top),3)+.32*pow(saturate(-top),4)+.55*spot;
    float detail=0;
    float4 glass=0;
    if(useImage>0) {
        float2 v=float2(scale*5,0);
        float3 dx=sampleAt(p+v)-sampleAt(p-v);
        float3 dy=sampleAt(p+v.yx)-sampleAt(p-v.yx);
        detail=smoothstep(.025,.36,length(dx)+length(dy));
        float t=1-saturate(d/(bevel*(1-.21*detail)));
        float tilt=t*t*(2.85-1.85*t);
        float3 ray=refract(float3(0,0,-1),float3(n*tilt,sqrt(max(.0001,1-tilt*tilt))),1/1.46);
        float2 src=p+ray.xy/max(.42,-ray.z)*scale*strength*(.86+.29*detail);
        float2 uv=uvMap.xy+src*uvMap.zw;
        if(tiled>0 || (all(uv>=0)&&all(uv<=1))) {
            float alpha=t*t*(3-2*t)*.84;
            float3 c=sampleAt(src)*.5+.25*(sampleAt(src+v*.13)+sampleAt(src-v*.13));
            glass=float4(c*alpha,alpha);
        }
    }
    float shade=exp(-abs(d-2.2)/1.65)*(.19-.12*top);
    glass=glass*(1-shade)+float4(.015,.03,.06,1)*shade;
    float shine=gloss*(exp(-abs(d-.68)/.58)*(key+.10*(1-detail))
        +(.12+.12*spot)*exp(-abs(d-3.6)/1.75)*saturate(-top)
        +.14*key*pow(1-saturate(d/bevel),2));
    return lerp(glass,float4(.97,.99,1,1),saturate(shine))*saturate(.5+d*scale)*fade;
}
