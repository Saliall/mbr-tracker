package com.saliall.simulationstudio;
import java.io.*;
import java.util.*;

public final class ProjectBook {
 static final int MAGIC=0x53535432,VERSION=4;
 public static final class Project{public long id;public String name;public Scene scene;Project(long id,String n,Scene s){this.id=id;name=n;scene=s;}}
 public final ArrayList<Project> projects=new ArrayList<>();
 private long next=1, selected;
 public ProjectBook(Scene first){create("Моя сцена",first);}
 private ProjectBook(){}
 public Project current(){for(Project p:projects)if(p.id==selected)return p;throw new IllegalStateException("No selected project");}
 public Project create(String name,Scene scene){if(projects.size()>=200)throw new IllegalArgumentException("Максимум 200 проектов");checkName(name);scene.validate();Project p=new Project(next++,name,scene.copy());projects.add(p);selected=p.id;return p;}
 /** Create a candidate book without mutating the existing projects or selection.
  * Only the new scene is copied; publish the candidate after successful atomic save. */
 ProjectBook withCreated(String name,Scene scene){ProjectBook candidate=new ProjectBook();candidate.next=next;candidate.selected=selected;candidate.projects.addAll(projects);candidate.create(name,scene);return candidate;}
 public void rename(String name){checkName(name);current().name=name.trim();}
 public void duplicate(){String n=current().name;create(n.substring(0,Math.min(n.length(),110))+" (копия)",current().scene);}
 public void select(long id){for(Project p:projects)if(p.id==id){selected=id;return;}throw new IllegalArgumentException("ID");}
 public void remove(){Project p=current();int ix=projects.indexOf(p);projects.remove(p);if(projects.isEmpty())create("Новая сцена",new Scene());else selected=projects.get(Math.min(ix,projects.size()-1)).id;}
 private static void checkName(String n){if(n==null||n.trim().isEmpty()||n.length()>120)throw new IllegalArgumentException("Название от 1 до 120 символов");}
 public byte[] encode()throws IOException{ByteArrayOutputStream buf=new ByteArrayOutputStream();try(DataOutputStream d=new DataOutputStream(buf)){d.writeInt(MAGIC);d.writeInt(VERSION);d.writeLong(next);d.writeLong(selected);d.writeInt(projects.size());for(Project p:projects){d.writeLong(p.id);d.writeUTF(p.name);p.scene.write(d);}}return buf.toByteArray();}
 public static ProjectBook decode(byte[] bytes)throws IOException{
  try(DataInputStream d=new DataInputStream(new ByteArrayInputStream(bytes))){if(d.readInt()!=MAGIC)throw new IOException("Unsupported project file");int version=d.readInt();if(version<1||version>VERSION)throw new IOException("Unsupported project version");ProjectBook b=new ProjectBook();b.next=d.readLong();b.selected=d.readLong();int n=d.readInt();if(n<1||n>200)throw new IOException("Invalid project count");HashSet<Long> ids=new HashSet<>();for(int i=0;i<n;i++){long id=d.readLong();String name=d.readUTF();checkName(name);if(id<=0||id>=b.next||!ids.add(id))throw new IOException("Invalid project ID");b.projects.add(new Project(id,name,Scene.read(d,version)));}b.current();if(d.read()!=-1)throw new IOException("Unexpected trailing bytes");return b;}
  catch(RuntimeException e){throw new IOException("Invalid project file",e);}
 }
}


