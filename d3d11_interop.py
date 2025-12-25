import ctypes
from ctypes import wintypes

# Load libraries
d3d11 = ctypes.windll.d3d11
dxgi = ctypes.windll.dxgi
d3d11_crt = ctypes.CDLL("d3d11.dll") # For D3D11CreateDevice

# Constants
D3D_DRIVER_TYPE_HARDWARE = 1
D3D11_CREATE_DEVICE_BGRA_SUPPORT = 0x20
D3D11_SDK_VERSION = 7

# GUIDs (Interfaces)
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8)
    ]

# ID3D11Device IID: db6f6ddb-ac77-4e88-8253-819df9bbf140
IID_ID3D11Device = GUID(0xdb6f6ddb, 0xac77, 0x4e88, (0x82, 0x53, 0x81, 0x9d, 0xf9, 0xbb, 0xf1, 0x40))

# IDXGIDevice IID: 54ec77fa-1377-44e6-8c32-88fd5f44c84c
IID_IDXGIDevice = GUID(0x54ec77fa, 0x1377, 0x44e6, (0x8c, 0x32, 0x88, 0xfd, 0x5f, 0x44, 0xc8, 0x4c))

# ID3D11Texture2D IID: 6f15aaf2-d208-4e89-9ab4-489535d34f9c
IID_ID3D11Texture2D = GUID(0x6f15aaf2, 0xd208, 0x4e89, (0x9a, 0xb4, 0x48, 0x95, 0x35, 0xd3, 0x4f, 0x9c))

# Helper to create D3D11 Device
def create_d3d11_device():
    feature_levels = (ctypes.c_uint * 1)(0xb000) # 11.0
    device = ctypes.c_void_p()
    context = ctypes.c_void_p()
    
    hr = d3d11.D3D11CreateDevice(
        None,                   # pAdapter (None = default)
        D3D_DRIVER_TYPE_HARDWARE,
        None,                   # Software
        D3D11_CREATE_DEVICE_BGRA_SUPPORT, 
        feature_levels,         # pFeatureLevels
        1,                      # FeatureLevels
        D3D11_SDK_VERSION,
        ctypes.byref(device),   # ppDevice
        None,                   # pFeatureLevel
        ctypes.byref(context)   # ppImmediateContext
    )
    
    if hr != 0:
        raise OSError(f"D3D11CreateDevice failed with hr={hex(hr)}")
        
    return device, context

# We also need CreateDirect3D11DeviceFromDXGIDevice
# This is usually in d3d11.dll or exposed via COM
# Actually it is a WinRT interop function.
# We might need to use `winsdk.windows.graphics.directx.direct3d11.CreateDirect3D11DeviceFromDXGIDevice` 
# IF it is exposed in python, otherwise we need to call the native function "CreateDirect3D11DeviceFromDXGIDevice"
# which is exported by d3d11.dll or dxgi.dll? 
# Correct: It is exported by d3d11.dll
CreateDirect3D11DeviceFromDXGIDevice = list(filter(lambda x: x.startswith("CreateDirect3D11DeviceFromDXGIDevice"), [k for k in ctypes.cdll.d3d11.__dict__ if isinstance(k, str)]))
# Wait, d3d11.dll allows us to CreateDevice, but CreateDirect3D11DeviceFromDXGIDevice is a global function
# exported by d3d11.dll usually only available if using C++/WinRT.
# Actually, it's exported by `d3d11.dll` as explicit export on some versions, or `d3d11.lib`.
# In Python ctypes, we can try accessing it. 
# But strictly speaking, we might need `CreateDirect3D11DeviceFromDXGIDevice` from `windows.graphics.directx.direct3d11.interop.dll`?
# Actually, `winsdk` often has `winsdk.windows.graphics.directx.direct3d11.create_direct3d11_device_from_dxgi_device(dxgi_device)`.
# We will check availability at runtime.

# IGraphicsCaptureItemInterop Interface
# IID: 3628E81B-3CAC-4C60-B7F4-23CE0E0C3356
IID_IGraphicsCaptureItemInterop = GUID(0x3628E81B, 0x3CAC, 0x4C60, (0xB7, 0xF4, 0x23, 0xCE, 0x0E, 0x0C, 0x33, 0x56))

class IGraphicsCaptureItemInterop(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]
    
    def CreateForWindow(self, hwnd):
        # Method index 3 (QueryInterface=0, AddRef=1, Release=2, CreateForWindow=3)
        # HRESULT CreateForWindow([in] HWND window, [in] REFIID riid, [out] void **result);
        CreateForWindow_func = ctypes.WINFUNCTYPE(
            ctypes.c_long, 
            ctypes.POINTER(IGraphicsCaptureItemInterop), 
            wintypes.HWND, 
            ctypes.POINTER(GUID), 
            ctypes.POINTER(ctypes.c_void_p)
        )(self.lpVtbl.contents[3])
        
        result = ctypes.c_void_p()
        # We want the IGraphicsCaptureItem interface (IInspectable really)
        # But in Python winsdk, we might need to get the object pointer and then cast it.
        # However, to be simple, we can return the raw pointer and let winsdk wrap it if possible, 
        # or we just return the IInspectable pointer.
        
        # Windows.Graphics.Capture.GraphicsCaptureItem IID (IInspectable)
        # But we really want to pass this to winsdk.
        # Let's ask for IInspectable (AF86E2E0-B12D-4c6a-9C5A-D7AA65101E90)
        IID_IInspectable = GUID(0xAF86E2E0, 0xB12D, 0x4c6a, (0x9C, 0x5A, 0xD7, 0xAA, 0x65, 0x10, 0x1E, 0x90))
        
        hr = CreateForWindow_func(ctypes.byref(self), hwnd, ctypes.byref(IID_IInspectable), ctypes.byref(result))
        if hr != 0:
            raise OSError(f"CreateForWindow failed with hr={hex(hr)}")
            
        return result

# Helper to get the interop interface factory
def create_item_for_window(hwnd):
    # We need to activate the GraphicsCaptureItem class factory, then QI for IGraphicsCaptureItemInterop
    # For simplicity, we can use RoGetActivationFactory
    
    # Load combase
    combase = ctypes.windll.combase
    
    # HSTRING handling
    # Convert string to HSTRING
    RoGetActivationFactory = combase.RoGetActivationFactory
    RoGetActivationFactory.argtypes = [ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
    RoGetActivationFactory.restype = ctypes.c_long
    
    # Create HSTRING for "Windows.Graphics.Capture.GraphicsCaptureItem"
    # We can use winsdk internal mechanisms or just ctypes
    WindowsCreateString = combase.WindowsCreateString
    WindowsCreateString.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    WindowsCreateString.restype = ctypes.c_long
    
    hstr = ctypes.c_void_p()
    cls_name = "Windows.Graphics.Capture.GraphicsCaptureItem"
    WindowsCreateString(cls_name, len(cls_name), ctypes.byref(hstr))
    
    factory = ctypes.c_void_p()
    hr = RoGetActivationFactory(hstr, ctypes.byref(IID_IGraphicsCaptureItemInterop), ctypes.byref(factory))
    
    # Clean up HSTRING
    combase.WindowsDeleteString(hstr)
    
    if hr != 0:
        raise OSError(f"RoGetActivationFactory failed with hr={hex(hr)}")
        
    interop = ctypes.cast(factory, ctypes.POINTER(IGraphicsCaptureItemInterop))
    item_ptr = interop.contents.CreateForWindow(hwnd)
    
    # Release factory
    # interop.Release() ... (skipped for brevity, but should be done)
    
    return item_ptr


# D3D11 Definitions for Texture Access
class D3D11_TEXTURE2D_DESC(ctypes.Structure):
    _fields_ = [
        ("Width", ctypes.c_uint),
        ("Height", ctypes.c_uint),
        ("MipLevels", ctypes.c_uint),
        ("ArraySize", ctypes.c_uint),
        ("Format", ctypes.c_uint),
        ("SampleDesc_Count", ctypes.c_uint),
        ("SampleDesc_Quality", ctypes.c_uint),
        ("Usage", ctypes.c_uint),
        ("BindFlags", ctypes.c_uint),
        ("CPUAccessFlags", ctypes.c_uint),
        ("MiscFlags", ctypes.c_uint),
    ]

D3D11_USAGE_STAGING = 3
D3D11_CPU_ACCESS_READ = 0x20000
D3D11_MAP_READ = 1

class D3D11_MAPPED_SUBRESOURCE(ctypes.Structure):
    _fields_ = [
        ("pData", ctypes.c_void_p),
        ("RowPitch", ctypes.c_uint),
        ("DepthPitch", ctypes.c_uint),
    ]

class ID3D11Resource(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]

class ID3D11Texture2D(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]
    
    def GetDesc(self):
        # Index 10
        GetDesc_func = ctypes.WINFUNCTYPE(None, ctypes.POINTER(ID3D11Texture2D), ctypes.POINTER(D3D11_TEXTURE2D_DESC))(self.lpVtbl.contents[10])
        desc = D3D11_TEXTURE2D_DESC()
        GetDesc_func(ctypes.byref(self), ctypes.byref(desc))
        return desc

class ID3D11Device(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]
    
    def CreateTexture2D(self, desc, initial_data=None):
        # Index 5
        CreateTexture2D_func = ctypes.WINFUNCTYPE(
            ctypes.c_long, 
            ctypes.POINTER(ID3D11Device), 
            ctypes.POINTER(D3D11_TEXTURE2D_DESC), 
            ctypes.c_void_p, 
            ctypes.POINTER(ctypes.POINTER(ID3D11Texture2D))
        )(self.lpVtbl.contents[5])
        
        texture = ctypes.POINTER(ID3D11Texture2D)()
        hr = CreateTexture2D_func(ctypes.byref(self), ctypes.byref(desc), initial_data, ctypes.byref(texture))
        if hr != 0:
            raise OSError(f"CreateTexture2D failed with hr={hex(hr)}")
        return texture

class ID3D11DeviceContext(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ctypes.c_void_p))]
    
    def CopyResource(self, dst, src):
        # Index 47
        CopyResource_func = ctypes.WINFUNCTYPE(
            None, 
            ctypes.POINTER(ID3D11DeviceContext), 
            ctypes.POINTER(ID3D11Resource), 
            ctypes.POINTER(ID3D11Resource)
        )(self.lpVtbl.contents[47])
        
        # Cast to ID3D11Resource
        p_dst = ctypes.cast(dst, ctypes.POINTER(ID3D11Resource))
        p_src = ctypes.cast(src, ctypes.POINTER(ID3D11Resource))
        CopyResource_func(ctypes.byref(self), p_dst, p_src)
        
    def Map(self, resource, subresource, map_type, map_flags):
        # Index 14
        Map_func = ctypes.WINFUNCTYPE(
            ctypes.c_long, 
            ctypes.POINTER(ID3D11DeviceContext), 
            ctypes.POINTER(ID3D11Resource), 
            ctypes.c_uint, 
            ctypes.c_uint, 
            ctypes.c_uint, 
            ctypes.POINTER(D3D11_MAPPED_SUBRESOURCE)
        )(self.lpVtbl.contents[14])
        
        mapped = D3D11_MAPPED_SUBRESOURCE()
        p_res = ctypes.cast(resource, ctypes.POINTER(ID3D11Resource))
        hr = Map_func(ctypes.byref(self), p_res, subresource, map_type, map_flags, ctypes.byref(mapped))
        if hr != 0:
            raise OSError(f"Map failed with hr={hex(hr)}")
        return mapped

    def Unmap(self, resource, subresource):
        # Index 15
        Unmap_func = ctypes.WINFUNCTYPE(
            None, 
            ctypes.POINTER(ID3D11DeviceContext), 
            ctypes.POINTER(ID3D11Resource), 
            ctypes.c_uint
        )(self.lpVtbl.contents[15])
        
        p_res = ctypes.cast(resource, ctypes.POINTER(ID3D11Resource))
        Unmap_func(ctypes.byref(self), p_res, subresource)


