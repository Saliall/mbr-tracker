package com.saliall.simulationstudio;

import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import javax.imageio.ImageIO;

/** Schematic renderer only, uses the exact core geometry and Optics.trace. */
final class DiagnosticFrames {
 static final int W=270,H=480;
 static Color color(int argb){return new Color(argb,true);}
 static Color color(int argb,double opacity){return new Color((argb>>16)&255,(argb>>8)&255,argb&255,(int)Math.max(0,Math.min(255,255*opacity)));}
 static void draw(SceneWorld world,Path path)throws IOException{
  BufferedImage img=new BufferedImage(W,H,BufferedImage.TYPE_INT_RGB);
  Graphics2D g=img.createGraphics();g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
  Scene s=world.scene;g.scale(.25,.25);g.setPaint(s.backgroundStyle.gradient?new GradientPaint(0,0,color(s.background),1080,1920,color(s.backgroundStyle.second)):color(s.background));g.fillRect(0,0,1080,1920);
  Map<Long,Scene.Body> remaining=new HashMap<>();for(Scene.Body b:world.bodies)remaining.put(b.id,b);
  ArrayList<Scene.Body> ordered=new ArrayList<>();for(Scene.Body old:s.objects){Scene.Body b=remaining.remove(old.id);if(b!=null)ordered.add(b);}for(Scene.Body b:world.bodies)if(remaining.containsKey(b.id))ordered.add(b);
  double top=Double.POSITIVE_INFINITY;
  for(Scene.Body b:ordered){object(g,b,world.tick);if(b.kind==Scene.Kind.RING)top=Math.min(top,b.y-b.radius);}
  for(Optics.Beam beam:Optics.trace(world.bodies)){g.setStroke(new BasicStroke(5));g.setColor(color(beam.color,beam.energy));g.draw(new Line2D.Double(beam.x,beam.y,beam.endX,beam.endY));}
  if(s.counter){float y=(float)(Double.isFinite(top)?Math.max(120,top-130):155);label(g,String.valueOf(world.ballCount()),540,y,84,s.counterColor,1);label(g,"BALLS",540,y+48,30,s.counterColor,1);}
  for(Caption c:s.captions)label(g,c.resolve(world,world.ballCount(),world.bodies.size(),world.tick,world.counter,s.gravity),(float)c.x,(float)c.y,(float)c.size,c.color,c.align);
  // Diagnostic marking, deliberately not part of video renderer.
  g.setColor(new Color(0,0,0,180));g.fillRect(0,1840,1080,80);label(g,String.format(Locale.ROOT,"DIAGNOSTIC  %.2f s  |  %d objects",Validator.seconds(world.tick),world.bodies.size()),540,1893,33,0xffffffff,1);
  g.dispose();ImageIO.write(img,"png",path.toFile());
 }
 static void label(Graphics2D g,String text,float x,float y,float size,int argb,int align){g.setFont(new Font(Font.SANS_SERIF,Font.BOLD,Math.max(1,(int)size)));g.setColor(color(argb));int w=g.getFontMetrics().stringWidth(text);g.drawString(text,x-(align==1?w/2f:align==2?w:0),y);}
 static void object(Graphics2D g,Scene.Body b,long tick){
  AffineTransform old=g.getTransform();g.translate(b.x,b.y);g.rotate(Math.toRadians(b.angle));
  Color base=color(b.color,b.style.opacity);g.setColor(base);Shape shape;boolean outline=false;
  switch(b.kind){
   case BALL:shape=new Ellipse2D.Double(-b.radius,-b.radius,b.radius*2,b.radius*2);break;
   case RECT:shape=new Rectangle2D.Double(-b.w/2,-b.h/2,b.w,b.h);break;
   case POLYGON:Path2D poly=new Path2D.Double();for(int i=0;i<b.sides;i++){double a=-Math.PI/2+2*Math.PI*i/b.sides;double x=Math.cos(a)*b.radius,y=Math.sin(a)*b.radius;if(i==0)poly.moveTo(x,y);else poly.lineTo(x,y);}poly.closePath();shape=poly;break;
   case LINE:shape=new Line2D.Double(-b.w/2,0,b.w/2,0);outline=true;g.setStroke(new BasicStroke((float)b.thickness,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));break;
   case RING:case ARC:double start=b.kind==Scene.Kind.RING?b.gap/2:0,sweep=b.kind==Scene.Kind.RING?360-b.gap:b.sweep;
    // Java arcs are counterclockwise in a y-down coordinate system.
    shape=new Arc2D.Double(-b.radius,-b.radius,b.radius*2,b.radius*2,-start,-sweep,Arc2D.OPEN);outline=true;g.setStroke(new BasicStroke((float)b.thickness,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));break;
   case FIELD:case PORTAL:case ZONE:shape=new Ellipse2D.Double(-b.radius,-b.radius,b.radius*2,b.radius*2);outline=true;g.setStroke(new BasicStroke(4));break;
   default:double r=b.kind==Scene.Kind.LASER?18:24;shape=new Ellipse2D.Double(-r,-r,r*2,r*2);g.setStroke(new BasicStroke(5));g.draw(new Line2D.Double(0,0,42,0));break;
  }
  if(outline)g.draw(shape);else{if(b.style.gradient){float r=(float)Math.max(5,b.extent());g.setPaint(new GradientPaint(-r,-r,base,r,r,color(b.style.second,b.style.opacity)));}g.fill(shape);}
  g.setTransform(old);
 }
 /** Pixel metrics on the same schematic body shapes; labels, trails, glows excluded. */
 static Map<String,Object> measure(SceneWorld w){
  BufferedImage bg=new BufferedImage(W,H,BufferedImage.TYPE_INT_RGB);
  Graphics2D g=bg.createGraphics();g.scale(.25,.25);Scene s=w.scene;
  g.setPaint(s.backgroundStyle.gradient?new GradientPaint(0,0,color(s.background),1080,1920,color(s.backgroundStyle.second)):color(s.background));g.fillRect(0,0,1080,1920);g.dispose();
  int[] base=((java.awt.image.DataBufferInt)bg.getRaster().getDataBuffer()).getData();
  BufferedImage layer=new BufferedImage(W,H,BufferedImage.TYPE_INT_ARGB);
  int[] pix=((java.awt.image.DataBufferInt)layer.getRaster().getDataBuffer()).getData();
  boolean[] occupied=new boolean[W*H],mobile=new boolean[W*H];long total=0,mobileTotal=0;double contrasts=0,mobileContrasts=0;
  ArrayList<Double> diameters=new ArrayList<>();ArrayList<Object> visibleBodies=new ArrayList<>();int bodies=0,mobiles=0;
  for(Scene.Body b:w.bodies){
   Arrays.fill(pix,0);g=layer.createGraphics();g.scale(.25,.25);object(g,b,w.tick);g.dispose();
   long area=0,overlap=0;double contrast=0;boolean moving=b.mode!=Scene.Mode.STATIC;
   double r=Math.max(65,Math.hypot(b.w,b.h)/2+Math.max(b.radius,b.thickness))+8;
   int l=Math.max(0,(int)Math.floor((b.x-r)/4)),right=Math.min(W,(int)Math.ceil((b.x+r)/4)),top=Math.max(0,(int)Math.floor((b.y-r)/4)),bottom=Math.min(H,(int)Math.ceil((b.y+r)/4));
   for(int y=top;y<bottom;y++)for(int x=l;x<right;x++){int i=y*W+x,p=pix[i];int a=p>>>24;if(a<=16)continue;
    if(occupied[i])overlap++;occupied[i]=true;if(moving)mobile[i]=true;area++;contrast+=contrast(p,base[i]);
   }
   if(area>0){visibleBodies.add(Validator.map("id",b.id,"mobile",moving,"area_fraction",area/(double)(W*H),"equivalent_diameter_px",4*Math.sqrt(area*4/Math.PI),"contrast",contrast/area,"prior_overlap_fraction",overlap/(double)area));bodies++;total+=area;contrasts+=contrast;if(moving){mobiles++;mobileTotal+=area;mobileContrasts+=contrast;diameters.add(4*Math.sqrt(area*4/Math.PI));}}
  }
  int bodyUnion=0;for(boolean v:occupied)if(v)bodyUnion++;
  Arrays.fill(pix,0);g=layer.createGraphics();g.scale(.25,.25);
  for(Optics.Beam beam:Optics.trace(w.bodies)){g.setStroke(new BasicStroke(5));g.setColor(color(beam.color,beam.energy));g.draw(new Line2D.Double(beam.x,beam.y,beam.endX,beam.endY));}g.dispose();
  int beams=0,union=0,mobileUnion=0,x0=W,x1=-1,y0=H,y1=-1;
  for(int i=0;i<pix.length;i++){if((pix[i]>>>24)>16){beams++;occupied[i]=true;}if(occupied[i]){union++;x0=Math.min(x0,i%W);x1=Math.max(x1,i%W);y0=Math.min(y0,i/W);y1=Math.max(y1,i/W);}if(mobile[i])mobileUnion++;}
  // beam pixels are not included in overlap, which measures body intersections only.
  Collections.sort(diameters);
  return Validator.map("t_s",Validator.seconds(w.tick),"coverage_fraction",union/(double)(W*H),"mobile_coverage_fraction",mobileUnion/(double)(W*H),"bbox_fraction",union==0?0:(x1-x0+1)*(y1-y0+1)/(double)(W*H),"mobile_overlap_fraction",mobileTotal==0?0:1-mobileUnion/(double)mobileTotal,"body_overlap_fraction",total==0?0:1-bodyUnion/(double)total,"visible_bodies",visibleBodies,"visible_count",bodies,"visible_mobile_count",mobiles,"mobile_median_equivalent_diameter_px",diameters.isEmpty()?null:diameters.get(diameters.size()/2),"contrast_mean",total==0?null:contrasts/total,"mobile_contrast_mean",mobileTotal==0?null:mobileContrasts/mobileTotal,"beam_coverage_fraction",beams/(double)(W*H));
 }
 static double channel(double x){x/=255;return x<=.04045?x/12.92:Math.pow((x+.055)/1.055,2.4);}
 static double luminance(int p){return .2126*channel((p>>16)&255)+.7152*channel((p>>8)&255)+.0722*channel(p&255);}
 static double contrast(int p,int bg){double a=(p>>>24)/255.0;int q=0;for(int sh=0;sh<=16;sh+=8)q|=(int)Math.round(((p>>sh)&255)*a+((bg>>sh)&255)*(1-a))<<sh;double x=luminance(q),y=luminance(bg);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);}
 static void contact(java.util.List<Path> paths,Path output)throws IOException{
  int columns=Math.min(4,paths.size()),rows=(paths.size()+columns-1)/columns;
  BufferedImage img=new BufferedImage(W*columns,H*rows,BufferedImage.TYPE_INT_RGB);Graphics2D g=img.createGraphics();
  for(int i=0;i<paths.size();i++)g.drawImage(ImageIO.read(paths.get(i).toFile()),i%columns*W,i/columns*H,null);
  g.dispose();ImageIO.write(img,"png",output.toFile());
 }
}
