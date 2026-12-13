"""One reviewed, fixed OpenCL kernel. Never compile a plan or an imported shader."""
import ctypes as c
from functools import lru_cache
import cv2 as cv
import numpy as np
from common import HERE

P,I,U,S=c.c_void_p,c.c_int,c.c_uint,c.c_size_t


def cpu(image,k):
    offset=max(1,round(image.shape[1]*.006))
    result=image.copy()
    result[:,:,0]=image[:,np.maximum(0,np.arange(image.shape[1])-offset),0]
    result[:,:,2]=image[:,np.minimum(image.shape[1]-1,np.arange(image.shape[1])+offset),2]
    return cv.addWeighted(image,1-k,result,k,0)


def check(err):
    if err: raise RuntimeError(f"OpenCL error {err}")


class Device:
    def __init__(self):
        self.resources=[]
        self.lib=c.WinDLL("OpenCL.dll",winmode=0x800)
        def fn(name,args,result=I):
            f=getattr(self.lib,"cl"+name)
            f.argtypes=args
            f.restype=result
            return f
        def create(name,args,*values):
            err=I()
            handle=fn("Create"+name,[*args,P],P)(*values,c.byref(err))
            check(err.value)
            resource={"Buffer":"MemObject","ProgramWithSource":"Program"}.get(name,name)
            self.resources.append((fn("Release"+resource,[P]),handle))
            return handle
        platforms=(P*16)()
        check(fn("GetPlatformIDs",[U,P,P])(16,platforms,None))
        devices=[]
        for platform in platforms:
            dev=P()
            if platform and not fn("GetDeviceIDs",[P,c.c_uint64,U,P,P])(platform,4,1,c.byref(dev),None):
                buf=c.create_string_buffer(256)
                check(fn("GetDeviceInfo",[P,U,S,P,P])(dev,0x102B,256,buf,None))
                devices.append((buf.value.decode(errors="replace"),dev))
        if not devices: raise RuntimeError("No OpenCL GPU")
        self.name,dev=max(devices,key=lambda d:"NVIDIA" in d[0])
        ctx=create("Context",[P,U,P,P,P],None,1,c.byref(dev),None,None)
        self.queue=create("CommandQueue",[P,P,c.c_uint64],ctx,dev,0)
        source=c.c_char_p((HERE/"prism.cl").read_bytes())
        program=create("ProgramWithSource",[P,U,P,P],ctx,1,c.byref(source),None)
        check(fn("BuildProgram",[P,U,P,P,P,P])(program,0,None,None,None,None))
        self.kernel=create("Kernel",[P,c.c_char_p],program,b"prism")
        self.set=fn("SetKernelArg",[P,U,S,P])
        self.dispatch=fn("EnqueueNDRangeKernel",[P,P,U,P,P,P,U,P,P])
        transfer=[P,P,U,S,S,P,U,P,P]
        self.write=fn("EnqueueWriteBuffer",transfer)
        self.read=fn("EnqueueReadBuffer",transfer)
        self.buffers=[create("Buffer",[P,c.c_uint64,S,P],ctx,flag,4096*4096*3,None) for flag in (4,2)]

    def apply(self,im,k):
        im=np.ascontiguousarray(im)
        h,w,_=im.shape
        if im.dtype!=np.uint8 or im.nbytes>4096*4096*3 or im.shape[2]!=3:
            raise ValueError("Expected bounded BGR frame")
        out=np.empty_like(im)
        a,b=self.buffers
        check(self.write(self.queue,a,1,0,im.nbytes,im.ctypes.data,0,None,None))
        for j,arg in enumerate((P(a),P(b),I(w),I(max(1,round(w*.006))),c.c_float(k))):
            check(self.set(self.kernel,j,c.sizeof(arg),c.byref(arg)))
        check(self.dispatch(self.queue,self.kernel,1,None,c.byref(S(h*w)),None,0,None,None))
        check(self.read(self.queue,b,1,0,out.nbytes,out.ctypes.data,0,None,None))
        return out

    def __del__(self):
        for release,obj in reversed(self.resources): release(obj)


@lru_cache(maxsize=1)
def backend():
    try:
        device=Device()
        im=np.random.default_rng(9).integers(0,256,(32,540,3),np.uint8)
        if cv.norm(device.apply(im,.63),cpu(im,.63),cv.NORM_INF)<=1:
            return device
    except (OSError,RuntimeError,AttributeError):
        pass
    return None


def apply(im,k):
    device=backend()
    if device:
        try:
            result=device.apply(im,k)
            apply.frames+=1
            return result
        except RuntimeError:
            pass
    apply.fallbacks+=1
    return cpu(im,k)


apply.frames=apply.fallbacks=0
