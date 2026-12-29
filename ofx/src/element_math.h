#pragma once
// CPU reference and Metal source share scalar layout, sampling and seeded masks.
// BEGIN ELEMENT MATH
struct ElementFrame {
    float ca, direction, lens, edge, radius, vignette, border;
    float zoom, tx, ty, cosine, sine, light;
    float spots, hair, size, opacity;
    int seed;
};

inline float feUnit(float x) { return x<0.f ? 0.f : x>1.f ? 1.f : x; }
inline float feSmooth(float x) { x=feUnit(x); return x*x*(3.f-2.f*x); }
inline float feSample(const float *src,int w,int h,float x,float y,int c) {
    x=x<0.f?0.f:x>float(w-1)?float(w-1):x;
    y=y<0.f?0.f:y>float(h-1)?float(h-1):y;
    int i=int(x),j=int(y),a=3*(j*w+i)+c;
    int b=i+1<w?a+3:a, nextRow=j+1<h?3*w:0;
    float u=x-i,v=y-j;
    return (src[a]*(1-u)+src[b]*u)*(1-v)+(src[a+nextRow]*(1-u)+src[b+nextRow]*u)*v;
}

// Each cell owns one bounded speck and one curved fibre. Centres stay
// inside the cell by more than their support, even at maximum size.
inline float feMask(float u,float v,const ElementFrame &e,int w,int h) {
    float aspect=float(w)/h;
    float x=u*18.f*aspect,y=v*18.f;
    int i=int(x),j=int(y);
    float m=0.f, aa=9.f/h;
    if(e.spots>0 && hash2(i,j,e.seed)<e.spots) {
        float dx=x-i-.2f-.6f*hash2(i,j,e.seed+1);
        float dy=y-j-.2f-.6f*hash2(i,j,e.seed+2);
        float r=e.size*(.009f+.025f*hash2(i,j,e.seed+3));
        m=feSmooth((r+aa-sqrtf(dx*dx+dy*dy))/(r*.48f+2*aa))*feUnit(r/aa);
    }
    if(e.hair>0 && hash2(i,j,e.seed+4)<e.hair) {
        float dx=x-i-.4f-.2f*hash2(i,j,e.seed+5);
        float dy=y-j-.4f-.2f*hash2(i,j,e.seed+6);
        float angle=6.2831853f*hash2(i,j,e.seed+7);
        float along=(dx*cosf(angle)+dy*sinf(angle))/(.095f*e.size);
        float crossAxis=dy*cosf(angle)-dx*sinf(angle)+.04f*along*along;
        float width=.006f*e.size;
        m+=feSmooth((width+aa-fabsf(crossAxis))/(2*aa))*feSmooth((1-fabsf(along))*5)*feUnit(width/aa);
    }
    return 1.f-e.opacity*feUnit(m);
}

inline void elementPixel(const float *src,float *out,int w,int h,int x,int y,const ElementFrame &e) {
    float u=(x+.5f)/w,v=(y+.5f)/h;
    float nx=2*u-1,ny=2*v-1;
    float r2=.5f*(nx*nx+ny*ny);
    float dx=(nx*.5f-e.tx)*w,dy=(ny*.5f-e.ty)*h;
    float scale=(1+e.lens*r2)/e.zoom;
    float sx=(w-1)*.5f+scale*(dx*e.cosine+dy*e.sine);
    float sy=(h-1)*.5f+scale*(dy*e.cosine-dx*e.sine);
    float stops=e.vignette*r2+e.border*feSmooth((fmaxf(fabsf(nx),fabsf(ny))-.82f)/.18f);
    float gain=e.light*exp2f(-stops);
    if(e.spots>0 || e.hair>0) gain*=feMask(u,v,e,w,h);
    float softness=e.edge*feSmooth((r2-.12f)/.65f);
    bool fixedImage=e.zoom==1 && e.tx==0 && e.ty==0 && e.sine==0 && e.lens==0;
    for(int c=0;c<3;++c) {
        float shift=(1-c)*e.ca*w/3840.f;
        float px=(fixedImage?float(x):sx)+shift*(nx*r2+e.direction);
        float py=(fixedImage?float(y):sy)+shift*ny*r2;
        float value=feSample(src,w,h,px,py,c);
        if(softness>0) {
            float d=e.radius*w/3840.f;
            float sum=0;
            for(int j=-1;j<=1;++j) for(int i=-1;i<=1;++i)
                sum+=feSample(src,w,h,px+i*d,py+j*d,c)*float((i?1:2)*(j?1:2));
            value+=softness*(sum*.0625f-value);
        }
        out[3*(y*w+x)+c]=value*gain;
    }
}
// END ELEMENT MATH
