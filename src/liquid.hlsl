cbuffer Frame : register(b0) {
    float2 size; float scale; float radius;
    float2 light; float strength; float bevel;
    float4 uvMap;
    float useImage; float gloss; float fade; float tiled;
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
float4 pixel(float4 position : SV_Position) : SV_Target {
    float2 p=position.xy, q=p-.5*size;
    float2 a=abs(q)-.5*size+radius;
    float d=(radius-length(max(a,0))-min(max(a.x,a.y),0))/scale;
    float2 n=max(a.x,a.y)>0?normalize(max(a,0))*sign(q):
        (a.x>a.y?float2(sign(q.x),0):float2(0,sign(q.y)));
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
