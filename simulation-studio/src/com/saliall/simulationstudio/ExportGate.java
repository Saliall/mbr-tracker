package com.saliall.simulationstudio;
import java.util.concurrent.atomic.AtomicBoolean;
/** Exactly one codec pipeline, including the legacy editor export. */
final class ExportGate {
 private static final AtomicBoolean busy=new AtomicBoolean();
 static boolean acquire(){return busy.compareAndSet(false,true);}
 static boolean busy(){return busy.get();}
 static void release(){busy.set(false);}
}
