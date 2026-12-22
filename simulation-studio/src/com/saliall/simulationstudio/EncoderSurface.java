package com.saliall.simulationstudio;

import android.graphics.Bitmap;
import android.opengl.*;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/** A recordable EGL window surface; frame timestamps are synthetic, not wall-clock. */
final class EncoderSurface implements AutoCloseable {
    private EGLDisplay display=EGL14.EGL_NO_DISPLAY;
    private EGLContext context=EGL14.EGL_NO_CONTEXT;
    private EGLSurface surface=EGL14.EGL_NO_SURFACE;
    private int program, texture;
    private final FloatBuffer vertices=ByteBuffer.allocateDirect(16*4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    EncoderSurface(Surface input) {
        try {
            display=EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            if(display==EGL14.EGL_NO_DISPLAY||!EGL14.eglInitialize(display,new int[2],0,new int[2],0))fail("eglInitialize");
            int[] attrs={EGL14.EGL_RED_SIZE,8,EGL14.EGL_GREEN_SIZE,8,EGL14.EGL_BLUE_SIZE,8,EGL14.EGL_RENDERABLE_TYPE,EGL14.EGL_OPENGL_ES2_BIT,EGL14.EGL_SURFACE_TYPE,EGL14.EGL_WINDOW_BIT,0x3142,1,EGL14.EGL_NONE};
            EGLConfig[] configs=new EGLConfig[1];int[] n=new int[1];
            if(!EGL14.eglChooseConfig(display,attrs,0,configs,0,1,n,0)||n[0]==0)fail("eglChooseConfig");
            context=EGL14.eglCreateContext(display,configs[0],EGL14.EGL_NO_CONTEXT,new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION,2,EGL14.EGL_NONE},0);
            surface=EGL14.eglCreateWindowSurface(display,configs[0],input,new int[]{EGL14.EGL_NONE},0);
            if(context==EGL14.EGL_NO_CONTEXT||surface==EGL14.EGL_NO_SURFACE||!EGL14.eglMakeCurrent(display,surface,surface,context))fail("eglMakeCurrent");
            int v=shader(GLES20.GL_VERTEX_SHADER,"attribute vec2 a; attribute vec2 u; varying vec2 uv; void main(){gl_Position=vec4(a,0.0,1.0);uv=u;}");
            int f=shader(GLES20.GL_FRAGMENT_SHADER,"precision mediump float; varying vec2 uv; uniform sampler2D s; void main(){gl_FragColor=texture2D(s,uv);}");
            program=GLES20.glCreateProgram();GLES20.glAttachShader(program,v);GLES20.glAttachShader(program,f);GLES20.glLinkProgram(program);
            GLES20.glDeleteShader(v);GLES20.glDeleteShader(f);GLES20.glGetProgramiv(program,GLES20.GL_LINK_STATUS,n,0);
            if(n[0]==0)throw new IllegalStateException(GLES20.glGetProgramInfoLog(program));
            int[] ids=new int[1];GLES20.glGenTextures(1,ids,0);texture=ids[0];GLES20.glBindTexture(GLES20.GL_TEXTURE_2D,texture);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D,GLES20.GL_TEXTURE_MIN_FILTER,GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D,GLES20.GL_TEXTURE_MAG_FILTER,GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D,GLES20.GL_TEXTURE_WRAP_S,GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D,GLES20.GL_TEXTURE_WRAP_T,GLES20.GL_CLAMP_TO_EDGE);
            vertices.put(new float[]{-1,-1,0,1,1,-1,1,1,-1,1,0,0,1,1,1,0}).position(0);
        }catch(RuntimeException e){close();throw e;}
    }
    private static void fail(String msg){throw new IllegalStateException(msg+" EGL "+Integer.toHexString(EGL14.eglGetError()));}
    private static int shader(int type,String src){int sh=GLES20.glCreateShader(type);GLES20.glShaderSource(sh,src);GLES20.glCompileShader(sh);int[] ok=new int[1];GLES20.glGetShaderiv(sh,GLES20.GL_COMPILE_STATUS,ok,0);if(ok[0]==0)throw new IllegalStateException(GLES20.glGetShaderInfoLog(sh));return sh;}
    void frame(Bitmap image,int index,int fps){
        GLES20.glViewport(0,0,image.getWidth(),image.getHeight());GLES20.glUseProgram(program);GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D,texture);
        if(index==0)GLUtils.texImage2D(GLES20.GL_TEXTURE_2D,0,image,0);else GLUtils.texSubImage2D(GLES20.GL_TEXTURE_2D,0,0,0,image);
        int a=GLES20.glGetAttribLocation(program,"a"),u=GLES20.glGetAttribLocation(program,"u");
        vertices.position(0);GLES20.glVertexAttribPointer(a,2,GLES20.GL_FLOAT,false,16,vertices);GLES20.glEnableVertexAttribArray(a);
        vertices.position(2);GLES20.glVertexAttribPointer(u,2,GLES20.GL_FLOAT,false,16,vertices);GLES20.glEnableVertexAttribArray(u);
        GLES20.glUniform1i(GLES20.glGetUniformLocation(program,"s"),0);GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP,0,4);
        if(GLES20.glGetError()!=GLES20.GL_NO_ERROR)throw new IllegalStateException("GL frame error");
        if(!EGLExt.eglPresentationTimeANDROID(display,surface,index*1_000_000_000L/fps)||!EGL14.eglSwapBuffers(display,surface))fail("present frame");
    }
    @Override public void close(){
        if(display!=EGL14.EGL_NO_DISPLAY){
            if(program!=0)GLES20.glDeleteProgram(program);
            if(texture!=0)GLES20.glDeleteTextures(1,new int[]{texture},0);
            EGL14.eglMakeCurrent(display,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_CONTEXT);
            if(surface!=EGL14.EGL_NO_SURFACE)EGL14.eglDestroySurface(display,surface);
            if(context!=EGL14.EGL_NO_CONTEXT)EGL14.eglDestroyContext(display,context);
            EGL14.eglReleaseThread();EGL14.eglTerminate(display);display=EGL14.EGL_NO_DISPLAY;
        }
    }
}
