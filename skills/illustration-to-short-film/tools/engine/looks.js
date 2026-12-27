// Looks: the last step of every frame. The drawn picture goes in, and what is seen comes out. Several can follow one another: ["ascii", "crt"].
// A look is {defaults, glsl}: the numbers and colours of film.json reach the shader as uniforms with the same name, and glsl has  vec3 look(vec2 p)  with p in pixels from the top left.
// There is: src(p) the picture, srcl(p, level) blurred 2^level px, h(p) h1(n) noise 0..1, r(p) soft noise, lum(c), R size, t seconds, beat 0..1 since the last beat, boil a number that changes 8 times a second.
const VERT = `#version 300 es
out vec2 v; void main(){ v=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(v*2.-1.,0.,1.); }`;
const HEAD = `#version 300 es
precision highp float; uniform sampler2D img, glyphs; uniform vec2 R; uniform float t, beat, boil, glitch, tic, first, dark; uniform vec4 cam; in vec2 v; out vec4 o;
float h1(float n){ return fract(sin(n*127.1+3.7)*43758.5453); }
float h(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float r(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y); }
float lum(vec3 c){ return dot(c,vec3(.299,.587,.114)); }
vec3 raw(vec2 p,float l){ p=clamp(p,vec2(.5),R-.5); return textureLod(img,vec2(p.x/R.x,1.-p.y/R.y),l).rgb; }
vec2 aim(vec2 p){ if(first<.5) return p; p-=R*.5; float s=sin(cam.w),c=cos(cam.w); p=mat2(c,-s,s,c)*p/cam.z; return p+cam.xy; }
vec3 srcl(vec2 p,float l){ if(first<.5||glitch<=0.) return raw(aim(p),l);
  float dx=0.,sep=5.*glitch; for(int i=0;i<9;i++){ float s=tic*13.7+float(i)*5.31; float y=h1(s)*R.y,k=(8.+pow(h1(s+1.),3.)*330.)*min(glitch,1.); if(p.y>y&&p.y<y+k&&h1(s+2.)<glitch*.9){ dx+=(h1(s+3.)-.5)*.57*R.x*glitch*(.25+h1(s+4.)); sep+=16.*glitch; } }
  dx+=(h1(floor(p.y/4.)+tic*3.1)-.5)*12.*glitch*glitch; p.x=mod(p.x+dx+R.x*4.,R.x); return vec3(raw(aim(p+vec2(sep,0.)),l).r,raw(aim(p),l).g,raw(aim(p-vec2(sep*1.15,0.)),l).b); }
vec3 src(vec2 p){ return srcl(p,0.); }
`;
const TAIL = `
void main(){ vec2 p=vec2(v.x,1.-v.y)*R; o=vec4(clamp(look(p),0.,1.)*(1.-dark),1.); }`;

export const LOOKS = {
  plain: { defaults: {}, glsl: `vec3 look(vec2 p){ return src(p); }` },
  // the line trembles 8 times a second and the pencil lets the grain of the paper show
  paper: { defaults: { tremble: 1, grain: 1, sheet: '#fdfbfc' }, glsl: `vec3 look(vec2 p){ vec2 d=(vec2(r(p/64.+boil*17.3),r(p/64.+vec2(31.,7.)+boil*9.1))-.5)*4.4+(vec2(r(p/9.+boil*5.7),r(p/9.+vec2(3.,70.)+boil*3.3))-.5)*1.7;
    vec3 c=src(p+d*tremble); float g=r(p/1.6)*.45+r(p/3.7+9.)*.33+r(p/vec2(44.,2.4))*.22, k=1.-min(c.r,min(c.g,c.b)); c=mix(c,sheet,smoothstep(.5,.82,g)*.42*grain*smoothstep(.05,.75,k)); return c*(1.-.045*grain*(g-.42)); }` },
  // characters: each cell chooses its own from how much ink there is under it. invert 1 = the dark lines light up, for drawings on white
  ascii: { defaults: { cell: 20, ink: '#ece7f2', back: '#050507', invert: 1, gain: 2.3, gamma: .8, color: 0, detail: .6, change: 12, glow: .5 }, glsl: `float cut(float n,vec2 f,float l){ vec2 c=vec2(mod(n,16.),0.); f=clamp(f,vec2(.04,.02),vec2(.96,.98)); return textureLod(glyphs,(c+f)/vec2(16.,1.),l).r; }
    float value(vec2 p,float l){ float a=lum(srcl(p,l)); a=mix(a,1.-a,invert); return pow(clamp(a*gain,0.,1.),gamma); }
    vec3 look(vec2 p){ vec2 cw=vec2(cell*.5,cell),id=floor(p/cw),f=p/cw-id,m=(id+.5)*cw; float q=value(m,max(0.,log2(cell*.62))),fine=value(p,0.); float hc=h(id+.5),pace=hc<.06?1.:(hc<.4?5.:14.),hg=h(id*1.7+floor((floor(t*change)+hc*37.)/pace)*3.1);
      float n=clamp(floor(q*14.+(hg-.5)*2.6),0.,15.); if(q<.03) n=0.; float g=smoothstep(.06,.72,cut(n,vec2(f.x,f.y),max(0.,log2(128./cell)-.35))); float b=g*clamp((.45*q+.8*mix(q,fine,detail))*(.86+.28*hg)*1.5,0.,1.)+max(fine-q-.12,0.)*detail;
      vec3 c=srcl(m,3.); c=mix(ink,c/max(max(c.r,max(c.g,c.b)),.05),color); vec3 s=mix(back,c,clamp(b,0.,1.)); return s+c*glow*.35*pow(value(p,5.),2.); }` },
  // two inks and paper, printed slightly out of place, with dots in the shadows
  print: { defaults: { dots: 9, inks: ['#e8557f', '#2f6fb5', '#2c2a3a'], sheet: '#f7f1e6', shift: 5, grain: 1 }, glsl: `float screen(vec2 p,float a,float v){ float s=sin(a),c=cos(a); vec2 q=mat2(c,-s,s,c)*p/dots; q=fract(q)-.5; float d=length(q)*1.42; return smoothstep(-.09,.09,sqrt(clamp(v,0.,1.))-d); }
    vec3 look(vec2 p){ vec2 a=vec2(shift,-shift*.6),b=-a*.8; float l=log2(dots*.5); vec3 A=srcl(p+a,l),B=srcl(p+b,l),C=src(p); float warm=clamp((min(A.r,1.)-min(A.g,A.b))*1.7+(1.-lum(A))*.25,0.,1.), cool=clamp((B.b-B.r)*1.9+(1.-lum(B))*.45,0.,1.), key=smoothstep(.62,.25,lum(C));
      float g=1.-grain*.35*smoothstep(.62,.9,r(p/2.1+3.)); vec3 c=sheet; c*=mix(vec3(1.),inks0,screen(p+a,.26,warm)*g); c*=mix(vec3(1.),inks1,screen(p+b,1.31,cool)*g); c=mix(c,inks2,key*g); return c*(1.-.05*grain*(r(p/1.7)-.5)); }` },
  // big pixels with few steps of colour
  pixel: { defaults: { cell: 9, steps: 7, dither: 1 }, glsl: `vec3 look(vec2 p){ vec2 id=floor(p/cell); vec3 c=srcl((id+.5)*cell,max(0.,log2(cell)-1.)); vec2 q=mod(id,4.); float b=mod(q.x+2.*q.y+floor(q.y*.5)*q.x,4.)/4.+.125; return floor(c*steps+.5+(b-.5)*.62*dither)/steps; }` },
  // an old monitor: scan lines, glow, dark corners, colours that separate at the edges
  crt: { defaults: { lines: .13, vignette: .95, glow: .9, spread: .0065, noise: .028, flicker: .025 }, glsl: `vec3 look(vec2 p){ vec2 c=p/R-.5,e=c*dot(c,c)*spread*R; vec3 k=vec3(src(p+e).r,src(p).g,src(p-e).b); vec3 l=max(srcl(p,4.)-.3,0.)+max(srcl(p,5.5)-.3,0.); k+=l*.5*glow*(1.-lum(srcl(p,6.))); k*=1.-lines*step(2.,mod(p.y,4.)); k*=1.-vignette*dot(c*vec2(.95,.8),c*vec2(.95,.8)); k*=1.-flicker*(.5-.5*sin(t*74.)); k+=(h(p+floor(t*24.)*17.3)-.5)*noise; return k/(1.+max(k-.82,0.)*.55); }` },
  // night: the same drawing with the light turned down, and lamps where it is clear
  night: { defaults: { tint: '#39427c', amount: .72, lamps: .8 }, glsl: `vec3 look(vec2 p){ vec3 c=src(p); float l=lum(c); vec3 n=c*mix(vec3(1.),tint*1.05,amount); float w=smoothstep(.12,.45,c.r-c.b)*smoothstep(.55,.85,l); vec3 g=max(srcl(p,5.)-.1,0.); float gw=smoothstep(.06,.3,g.r-g.b); return n+(c*w+vec3(1.,.72,.38)*gw*.35)*lamps*amount; }` },
};

const rgb = c => { const m = /^#?([0-9a-f]{6})$/i.exec(c); if (!m) throw Error('colours of a look are written #rrggbb: ' + c); const n = parseInt(m[1], 16); return [n >> 16, n >> 8 & 255, n & 255].map(x => x / 255); };
const flat = o => Object.fromEntries(Object.entries(o).flatMap(([k, v]) => Array.isArray(v) ? v.map((x, i) => [k + i, x]) : [[k, v]]));
export const chain = l => (Array.isArray(l) ? l : [l || 'plain']).map(x => typeof x === 'string' ? { name: x } : x);

export function screen(W, H) { // the canvas that is seen, with its own graphics memory
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; cv.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;display:block';
  const gl = cv.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false, alpha: false }), made = new Map();
  const tex = (min, wrap = gl.CLAMP_TO_EDGE) => { const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, min], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, wrap], [gl.TEXTURE_WRAP_T, wrap]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return x; };
  const picture = tex(gl.LINEAR_MIPMAP_LINEAR), mids = []; gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  const mid = i => mids[i] ||= (() => { const x = tex(gl.LINEAR_MIPMAP_LINEAR); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, x, 0); return { x, f }; })();
  const letters = document.createElement('canvas'); letters.width = 1024; letters.height = 128; { const a = letters.getContext('2d'); a.fillStyle = '#000'; a.fillRect(0, 0, 1024, 128); a.fillStyle = '#fff'; a.textAlign = 'center'; [...' .:-0101+=8#%@'].forEach((c, i) => { a.font = `${i > 5 ? 700 : 400} 104px "DejaVu Sans Mono","Menlo","Consolas",monospace`; a.fillText(c, i * 64 + 32, 98); }); a.fillRect(14 * 64 + 6, 8, 14, 112); a.fillRect(14 * 64 + 26, 8, 14, 112); a.fillRect(14 * 64 + 46, 8, 12, 112); a.fillRect(15 * 64 + 3, 6, 58, 116); }
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); const glyphs = tex(gl.LINEAR_MIPMAP_LINEAR); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, letters); gl.generateMipmap(gl.TEXTURE_2D); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  function program(name, d, glsl) {
    if (made.has(name)) return made.get(name); const types = Object.entries(flat(d)).map(([k, v]) => `uniform ${typeof v === 'string' ? 'vec3' : 'float'} ${k};`).join(' '), pr = gl.createProgram();
    for (const [k, s] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, HEAD + types + '\n' + glsl + TAIL]]) { const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error(`look "${name}": ` + gl.getShaderInfoLog(x)); gl.attachShader(pr, x); }
    gl.linkProgram(pr); const at = {}, u = k => at[k] ??= gl.getUniformLocation(pr, k); made.set(name, { pr, u }); return { pr, u }; }
  const px = new Uint8Array(4 * 64);
  return { cv, gl,
    show(from, looks, now, own = {}, part = 1) { // true if the graphics card really drew it. part < 1: only that much of it, over what was there
      if (gl.isContextLost()) return false; gl.bindTexture(gl.TEXTURE_2D, picture); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, from); let last = picture;
      looks.forEach((l, i) => { const L = own[l.name] || LOOKS[l.name]; if (!L) throw Error(`there is no look "${l.name}"; there are ${Object.keys({ ...LOOKS, ...own }).join(', ')}`); const d = { ...L.defaults, ...l }; delete d.name; const { pr, u } = program(l.name, L.defaults, L.glsl), end = i === looks.length - 1, out = end ? null : mid(i);
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, last); gl.generateMipmap(gl.TEXTURE_2D); gl.bindFramebuffer(gl.FRAMEBUFFER, out && out.f); gl.viewport(0, 0, W, H); gl.useProgram(pr); gl.uniform1i(u('img'), 0); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, glyphs); gl.uniform1i(u('glyphs'), 1); gl.activeTexture(gl.TEXTURE0);
        for (const [k, v] of Object.entries(flat(d))) { if (typeof v === 'string') gl.uniform3f(u(k), ...rgb(v)); else gl.uniform1f(u(k), +v); }
        gl.uniform2f(u('R'), W, H); gl.uniform4f(u('cam'), ...now.cam); for (const k of ['t', 'beat', 'boil', 'glitch', 'tic']) gl.uniform1f(u(k), now[k]); gl.uniform1f(u('first'), i ? 0 : 1); gl.uniform1f(u('dark'), end ? now.dark : 0); if (end && part < 1) { gl.enable(gl.BLEND); gl.blendColor(0, 0, 0, part); gl.blendFunc(gl.CONSTANT_ALPHA, gl.ONE_MINUS_CONSTANT_ALPHA); } gl.drawArrays(gl.TRIANGLES, 0, 3); gl.disable(gl.BLEND); if (out) last = out.x; });
      gl.finish(); px.fill(0); gl.readPixels(W / 2 - 32, H / 2, 64, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return !gl.isContextLost() && gl.getError() === 0 && (px[3] > 250 || part < 1); },
    drop() { cv.remove(); gl.getExtension('WEBGL_lose_context')?.loseContext(); } };
}
