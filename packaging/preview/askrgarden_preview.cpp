// Thumbnails of .askrgarden files in Windows Explorer: an IThumbnailProvider that shows the picture kept inside the
// document ("preview": {"view": PNG in base64}, written by treegen/project.py near the start of the file).
//
// It draws nothing itself and opens no other file. Explorer hands it a read-only stream (IInitializeWithStream), which
// also lets Windows run it in its isolated process instead of inside Explorer. The installer registers it
// (packaging/askrgarden.iss); there is no DllRegisterServer. Build: packaging/preview/build.cmd.
#define NOMINMAX
#include <windows.h>
#include <objidl.h>
#include <shlwapi.h>
#include <thumbcache.h>
#include <wincodec.h>
#include <wincrypt.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <new>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;

// {B4C2F6D8-5E1A-4C37-8F0B-6D92A1E7C345}: also in askrgarden.iss.
static const CLSID CLSID_Preview = {0xb4c2f6d8, 0x5e1a, 0x4c37, {0x8f, 0x0b, 0x6d, 0x92, 0xa1, 0xe7, 0xc3, 0x45}};
static const size_t HEAD = 1 << 20;  // the picture comes before the graph in the file
static std::atomic<long> objects{0};

static size_t skip_space(const std::string& s, size_t i) {
    while (i < s.size() && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t')) ++i;
    return i;
}

// The index right after `"key" : <open>`, from `from` on, or npos.
static size_t after_key(const std::string& s, const char* key, char open, size_t from) {
    const std::string quoted = std::string("\"") + key + "\"";
    for (size_t at = s.find(quoted, from); at != std::string::npos; at = s.find(quoted, at + 1)) {
        size_t i = skip_space(s, at + quoted.size());
        if (i >= s.size() || s[i] != ':') continue;
        i = skip_space(s, i + 1);
        if (i < s.size() && s[i] == open) return i + 1;
    }
    return std::string::npos;
}

static bool picture(const std::string& json, std::vector<BYTE>& out) {
    const size_t block = after_key(json, "preview", '{', 0);
    if (block == std::string::npos) return false;
    const size_t start = after_key(json, "view", '"', block);
    if (start == std::string::npos) return false;
    const size_t end = json.find('"', start);
    if (end == std::string::npos || end == start) return false;
    DWORD size = 0;
    const DWORD length = static_cast<DWORD>(end - start);
    if (!CryptStringToBinaryA(json.data() + start, length, CRYPT_STRING_BASE64, nullptr, &size, nullptr, nullptr)) return false;
    out.resize(size);
    return CryptStringToBinaryA(json.data() + start, length, CRYPT_STRING_BASE64, out.data(), &size, nullptr, nullptr) &&
           size > 8 && out[0] == 0x89 && out[1] == 'P' && out[2] == 'N' && out[3] == 'G';
}

class Preview final : public IInitializeWithStream, public IThumbnailProvider {
public:
    Preview() { ++objects; }

    IFACEMETHODIMP QueryInterface(REFIID id, void** out) override {
        static const QITAB table[] = {QITABENT(Preview, IInitializeWithStream), QITABENT(Preview, IThumbnailProvider), {0}};
        return QISearch(this, table, id, out);
    }
    IFACEMETHODIMP_(ULONG) AddRef() override { return ++count_; }
    IFACEMETHODIMP_(ULONG) Release() override {
        const long left = --count_;
        if (!left) delete this;
        return left;
    }

    IFACEMETHODIMP Initialize(IStream* stream, DWORD) override {
        if (stream_) return HRESULT_FROM_WIN32(ERROR_ALREADY_INITIALIZED);
        if (!stream) return E_POINTER;
        stream_ = stream;
        return S_OK;
    }

    IFACEMETHODIMP GetThumbnail(UINT side, HBITMAP* bitmap, WTS_ALPHATYPE* alpha) override {
        if (!bitmap || !alpha) return E_POINTER;
        *bitmap = nullptr;
        *alpha = WTSAT_UNKNOWN;
        if (!stream_ || !side) return E_UNEXPECTED;
        try {
            return draw(side, bitmap, alpha);
        } catch (const std::bad_alloc&) {
            return E_OUTOFMEMORY;
        } catch (...) {
            return E_FAIL;
        }
    }

private:
    ~Preview() { --objects; }

    HRESULT draw(UINT side, HBITMAP* bitmap, WTS_ALPHATYPE* alpha) {
        std::string json(HEAD, '\0');
        size_t filled = 0;
        while (filled < HEAD) {
            ULONG got = 0;
            const HRESULT read = stream_->Read(&json[filled], static_cast<ULONG>(HEAD - filled), &got);
            if (FAILED(read)) return read;
            if (!got) break;
            filled += got;
        }
        json.resize(filled);
        std::vector<BYTE> png;
        if (!picture(json, png)) return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);  // saved before pictures: the icon shows

        ComPtr<IWICImagingFactory> wic;
        HRESULT hr = CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic));
        ComPtr<IStream> memory;
        memory.Attach(SHCreateMemStream(png.data(), static_cast<UINT>(png.size())));
        if (SUCCEEDED(hr) && !memory) hr = E_OUTOFMEMORY;
        ComPtr<IWICBitmapDecoder> decoder;
        if (SUCCEEDED(hr)) hr = wic->CreateDecoder(GUID_ContainerFormatPng, nullptr, &decoder);
        if (SUCCEEDED(hr)) hr = decoder->Initialize(memory.Get(), WICDecodeMetadataCacheOnDemand);
        ComPtr<IWICBitmapFrameDecode> frame;
        if (SUCCEEDED(hr)) hr = decoder->GetFrame(0, &frame);
        UINT w = 0, h = 0;
        if (SUCCEEDED(hr)) hr = frame->GetSize(&w, &h);
        if (FAILED(hr)) return hr;
        if (!w || !h || w > 8192 || h > 8192) return E_INVALIDARG;

        // Premultiplied before it is scaled, or the empty pixels around the leaves would darken their edges.
        ComPtr<IWICFormatConverter> pixels;
        hr = wic->CreateFormatConverter(&pixels);
        if (SUCCEEDED(hr)) hr = pixels->Initialize(frame.Get(), GUID_WICPixelFormat32bppPBGRA, WICBitmapDitherTypeNone, nullptr, 0,
                                                   WICBitmapPaletteTypeCustom);
        const double scale = std::min(1.0, static_cast<double>(side) / std::max(w, h));
        const UINT width = std::max(1u, static_cast<UINT>(w * scale + .5)), height = std::max(1u, static_cast<UINT>(h * scale + .5));
        ComPtr<IWICBitmapScaler> scaler;
        if (SUCCEEDED(hr)) hr = wic->CreateBitmapScaler(&scaler);
        if (SUCCEEDED(hr)) hr = scaler->Initialize(pixels.Get(), width, height, WICBitmapInterpolationModeFant);
        if (FAILED(hr)) return hr;

        BITMAPINFO info = {};
        info.bmiHeader.biSize = sizeof(info.bmiHeader);
        info.bmiHeader.biWidth = static_cast<LONG>(width);
        info.bmiHeader.biHeight = -static_cast<LONG>(height);
        info.bmiHeader.biPlanes = 1;
        info.bmiHeader.biBitCount = 32;
        info.bmiHeader.biCompression = BI_RGB;
        void* bits = nullptr;
        HBITMAP made = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, &bits, nullptr, 0);
        if (!made) return E_OUTOFMEMORY;
        hr = scaler->CopyPixels(nullptr, width * 4, width * height * 4, static_cast<BYTE*>(bits));
        if (FAILED(hr)) {
            DeleteObject(made);
            return hr;
        }
        *bitmap = made;
        *alpha = WTSAT_ARGB;
        return S_OK;
    }

    std::atomic<long> count_{1};
    ComPtr<IStream> stream_;
};

class Factory final : public IClassFactory {
public:
    Factory() { ++objects; }
    IFACEMETHODIMP QueryInterface(REFIID id, void** out) override {
        static const QITAB table[] = {QITABENT(Factory, IClassFactory), {0}};
        return QISearch(this, table, id, out);
    }
    IFACEMETHODIMP_(ULONG) AddRef() override { return ++count_; }
    IFACEMETHODIMP_(ULONG) Release() override {
        const long left = --count_;
        if (!left) delete this;
        return left;
    }
    IFACEMETHODIMP CreateInstance(IUnknown* outer, REFIID id, void** out) override {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (outer) return CLASS_E_NOAGGREGATION;
        Preview* made = new (std::nothrow) Preview();
        if (!made) return E_OUTOFMEMORY;
        const HRESULT hr = made->QueryInterface(id, out);
        made->Release();
        return hr;
    }
    IFACEMETHODIMP LockServer(BOOL lock) override {
        objects += lock ? 1 : -1;
        return S_OK;
    }

private:
    ~Factory() { --objects; }
    std::atomic<long> count_{1};
};

STDAPI DllGetClassObject(REFCLSID id, REFIID what, void** out) {
    if (!out) return E_POINTER;
    *out = nullptr;
    if (id != CLSID_Preview) return CLASS_E_CLASSNOTAVAILABLE;
    Factory* factory = new (std::nothrow) Factory();
    if (!factory) return E_OUTOFMEMORY;
    const HRESULT hr = factory->QueryInterface(what, out);
    factory->Release();
    return hr;
}

STDAPI DllCanUnloadNow() { return objects == 0 ? S_OK : S_FALSE; }

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) DisableThreadLibraryCalls(module);
    return TRUE;
}
