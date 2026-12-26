// SPDX-License-Identifier: MIT
// UCL contributors. Win32 control panel for the per-session native worker.
// No Qt, Python, controller enumeration or radio access in this application.
#define NOMINMAX
#include <windows.h>
#include <filesystem>
#include <string>
#include <array>
#include <charconv>
#include <string_view>
#include <memory>

namespace {
using Handle=std::unique_ptr<void,decltype(&CloseHandle)>;
constexpr auto title=L"Universal Controller Link";
constexpr auto klass=L"UCL.Native.Session.Core030";
constexpr COLORREF ink=RGB(233,238,251),muted=RGB(163,177,207),mint=RGB(119,230,197);
constexpr COLORREF page=RGB(19,24,37), card=RGB(33,41,61);
struct Snapshot {int mode=0,slots=0;};
Snapshot read_state(bool demo) {
    auto key=demo?L"Local\\UCL.Core53.Test.State":L"Local\\UCL.Core53.State";
    Handle file(OpenFileMappingW(FILE_MAP_READ,FALSE,key),CloseHandle);
    if(!file) return {};
    auto view=static_cast<const LONG*>(MapViewOfFile(file.get(),FILE_MAP_READ,0,0,4));
    if(!view) return {};
    LONG v=*view;
    UnmapViewOfFile(view);
    if(v<256 || v>0xc0f || (v&240) || ((v>>8)==3)!=demo) return {};
    return {int(v>>8),int(v&15)};
}
const wchar_t* label(int mode) {
    static constexpr const wchar_t* names[]={L"Core offline",L"SDL   /   Xbox 360",L"SDL   /   DualShock 4",
        L"Offline simulation",L"Windows BLE   /   Xbox 360",L"Windows BLE   /   DS4",L"USB BLE   /   Xbox 360",
        L"USB BLE   /   DS4",L"Classic   /   Xbox 360",L"Classic   /   DS4",L"Looking for SYNC",L"Setting the host",L"Wake to confirm"};
    return names[mode];
}
struct Panel {
    HWND window{},route{},profile{},source{},start{},stop{},detach{};
    HFONT regular{},headline{};
    Handle process{nullptr,CloseHandle};
    Snapshot state;
    bool testing=false;
    static constexpr const wchar_t* commands[]={L"--demo",L"--xbox",L"--ds4",L"--sync-left",L"--sync-right",L"--sync-pro",
        L"--saved-joycons",L"--saved-joycons-ds4",L"--saved-pro",L"--saved-pro-ds4",L"--forget-native",
        L"--u-left",L"--u-right",L"--u-pro",L"--r-left",L"--r-right",L"--r-pro",
        L"--ur-pair",L"--ru-pair",L"--u-saved",L"--r-saved",L"--u-forget",L"--r-forget",
        L"--ur-pair-ds4",L"--ru-pair-ds4",L"--u-saved-ds4",L"--r-saved-ds4"};
    static bool pairing(int k){return (k>=3 && k<=5) || (k>=11 && k<=16);}
    static bool forgetting(int k){return k==10 || k==21 || k==22;}
    static bool playing(int k){return k>0 && k<count && !pairing(k) && !forgetting(k);}
    static constexpr int count=sizeof(commands)/sizeof(*commands);
    int running=-1;
    int choice() const {
        auto index=SendMessageW(source,CB_GETCURSEL,0,0);
        return int(SendMessageW(source,CB_GETITEMDATA,index,0));
    }
    void filter(int group) {
        SendMessageW(source,CB_RESETCONTENT,0,0);
        int index=0;
        for(auto name:{L"Offline simulation",L"SDL gamepads to Xbox 360",L"SDL gamepads to DualShock 4",
            L"Pair Joy-Con 2 (L) via Windows BLE",L"Pair Joy-Con 2 (R) via Windows BLE",L"Pair Switch 2 Pro via Windows BLE",
            L"Saved Joy-Con 2 pair to Xbox 360",L"Saved Joy-Con 2 pair to DualShock 4",L"Saved Switch 2 Pro to Xbox 360",
            L"Saved Switch 2 Pro to DualShock 4",L"Forget Windows BLE route entries",
            L"U   /   Pair Joy-Con 2 (L)",L"U   /   Pair Joy-Con 2 (R)",L"U   /   Pair Switch 2 Pro",
            L"R   /   Pair Joy-Con 2 (L)",L"R   /   Pair Joy-Con 2 (R)",L"R   /   Pair Switch 2 Pro",
            L"U left + R right to Xbox 360",L"R left + U right to Xbox 360",
            L"U   /   Saved Switch 2 Pro to Xbox 360",L"R   /   Saved Switch 2 Pro to Xbox 360",
            L"U   /   Forget USB route entries",L"R   /   Forget USB route entries",
            L"U left + R right to DS4",L"R left + U right to DS4",
            L"U   /   Saved Switch 2 Pro to DS4",L"R   /   Saved Switch 2 Pro to DS4"}) {
            int family=index<3?0:index<=10?1:index<=13 || index==19 || index==21 || index==25?2:
                       index<=16 || index==20 || index==22 || index==26?3:4;
            if(family==group) {
                auto k=SendMessageW(source,CB_ADDSTRING,0,reinterpret_cast<LPARAM>(name));
                SendMessageW(source,CB_SETITEMDATA,k,index);
            }
            ++index;
        }
        SendMessageW(source,CB_SETCURSEL,0,0);
    }
    int dpi=96;
    std::wstring message;
    int px(int v)const{return MulDiv(v,dpi,96);}
    bool demo()const{return choice()==0;}
    void tick() {
        if(process && WaitForSingleObject(process.get(),0)==WAIT_OBJECT_0) {
            DWORD code=1;
            GetExitCodeProcess(process.get(),&code);
            process.reset();
            message=code==0?(pairing(running)?L"Host confirmed and saved. Choose a saved input to play.":
                forgetting(running)?L"Native BLE entries removed.":L"Core stopped."):
                code==21?L"Selected USB adapter unavailable or duplicated. Check its existing driver.":
                code==22?L"Dedicated link expired. The virtual pad was released.":
                code==24?L"Adapter identity or Realtek firmware check failed.":
                code==25?L"Required controller characteristics were unavailable.":
                code==31?L"No default Windows LE adapter.":
                code==32?L"No unique controller in SYNC. Try one controller at a time.":
                code==33?L"Host change interrupted. Pairing is unconfirmed.":
                code==34?L"No matching wake advertisement. Host change is unconfirmed.":
                code==35?L"Could not update the private native controller list.":
                code==36?L"No matching entry for this adapter. Pair each required controller first.":
                code==37?L"Scan cancelled.":
                code==17?L"No complete input for 60 seconds. Wake the controller and restart.":
                code==2?L"Close the main UCL dashboard before starting input.":
                code==12?L"ViGEmBus is unavailable. No drivers were changed.":
                L"Worker exited with code "+std::to_wstring(code)+L".";
        }
        state=testing?Snapshot{3,5}:read_state(demo());
        bool busy=state.mode || process;
        EnableWindow(route,!busy);
        if(!busy && choice()==count) {
            filter(0);
            SendMessageW(route,CB_SETCURSEL,0,0);
        }
        EnableWindow(start,!busy);
        EnableWindow(stop,state.mode!=0);
        EnableWindow(source,!busy);
        int selected=choice();
        EnableWindow(profile,!busy && playing(selected));
        SetWindowTextW(start,demo()?L"Run simulation":forgetting(selected)?L"Forget entries":
                       pairing(selected)?L"Pair controller":L"Start Core");
        InvalidateRect(window,nullptr,FALSE);
    }
    void begin() {
        if(testing || process || state.mode) return;
        int choice=this->choice();
        if(choice<0 || choice>=count) return;
        auto prompt=forgetting(choice)?L"Clear all native roles for the selected route only? Windows and dashboard pairings are unchanged.":
            pairing(choice)?L"Hold SYNC on only the selected controller. Replace its previous host with this PC and save it for native play? This can require pairing again on your console.":
            L"Open the selected controllers and create virtual pads? Detaching leaves Core running.";
        if(choice && MessageBoxW(window,prompt,
            title,MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION)!=IDYES) return;
        wchar_t path[32768]{};
        DWORD size=GetModuleFileNameW(nullptr,path,32768);
        if(!size || size>=32768) return;
        auto exe=std::filesystem::path(path).parent_path()/L"ucl_service.exe";
        auto command=L"\""+exe.wstring()+L"\" "+commands[choice];
        if(playing(choice)) {
            auto variant=SendMessageW(profile,CB_GETCURSEL,0,0);
            if(variant==1) command+=L" --swap";
            if(variant==2) command+=L" --deadzone";
        }
        running=choice;
        STARTUPINFOW startup{};
        startup.cb=sizeof(startup);
        PROCESS_INFORMATION info{};
        if(!CreateProcessW(exe.c_str(),command.data(),nullptr,nullptr,FALSE,CREATE_NO_WINDOW,
                           nullptr,nullptr,&startup,&info)) message=L"Could not start ucl_service.exe.";
        else {
            CloseHandle(info.hThread);
            process.reset(info.hProcess);
            message=L"Starting Core...";
        }
        tick();
    }
    void end() {
        if(testing || !state.mode) return;
        if(!demo() && MessageBoxW(window,state.mode>=10?L"Cancel pairing? An earlier host write may already have reached the controller.":L"Stop native Core and release its gamepads?",
                    title,MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION)!=IDYES) return;
        Handle signal(OpenEventW(EVENT_MODIFY_STATE,FALSE,demo()?L"Local\\UCL.Core53.Test.Stop":L"Local\\UCL.Core53.Stop"),CloseHandle);
        if(signal) SetEvent(signal.get());
        tick();
    }
    void draw(HDC dc) {
        RECT client;
        GetClientRect(window,&client);
        auto bg=CreateSolidBrush(page),tile=CreateSolidBrush(card);
        FillRect(dc,&client,bg);
        SetBkMode(dc,TRANSPARENT);
        auto old=SelectObject(dc,regular);
        auto text=[&](int x,int y,int w,int h,const wchar_t* s,COLORREF color) {
            RECT r{px(x),px(y),px(x+w),px(y+h)};
            SetTextColor(dc,color);
            DrawTextW(dc,s,-1,&r,DT_LEFT|DT_TOP|DT_WORDBREAK|DT_NOPREFIX);
        };
        text(24,18,480,22,L"UCL    /    NATIVE CORE                                          CORE 0.3.0",mint);
        SelectObject(dc,headline);
        text(24,46,480,42,label(state.mode),ink);
        SelectObject(dc,regular);
        for(int i=0;i<4;++i) {
            int x=24+i*119;
            RECT r{px(x),px(178),px(x+109),px(245)};
            FillRect(dc,&r,tile);
            bool live=state.slots&(1<<i);
            text(x+12,187,88,22,(L"Player "+std::to_wstring(i+1)).c_str(),muted);
            text(x+12,212,88,22,live?L"Connected":L"Free",live?mint:ink);
        }
        auto choice=this->choice();
        auto note=state.mode==10?L"Hold SYNC on the selected controller for discovery. Keep other controllers out of SYNC.":
            state.mode==11?L"Writing the selected host. Keep the controller awake.":
            state.mode==12?L"Press a regular button now. Waiting up to 30 seconds for this PC’s host address.":
            state.mode==3?L"Simulated slots only. No radio or game output. Ends after 30 seconds.":
            state.mode?L"Detach leaves Core running. Reopen this window to check the session or stop Core.":
            !message.empty()?message.c_str():demo()?L"Preview the player slots without opening any devices.":
            forgetting(int(choice))?L"Only this route's native records will be removed. You can pair again immediately.":
            choice>=11?L"Experimental USB mode. U = 2357:0604, R = 0BDA:8771. A joined pair needs both radios. No driver changes.":
            L"Close the dashboard first. Windows BLE uses the default Windows adapter. Pair each hand separately.";
        text(24,260,465,55,note,muted);
        SelectObject(dc,old);
        DeleteObject(bg);
        DeleteObject(tile);
    }
    void setup() {
        dpi=GetDpiForWindow(window);
        auto font=[&](int size,int weight){
            return CreateFontW(-px(size),0,0,0,weight,FALSE,FALSE,FALSE,DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,L"Segoe UI");
        };
        regular=font(15,FW_NORMAL);
        headline=font(25,FW_SEMIBOLD);
        auto control=[&](const wchar_t* type,const wchar_t* name,int id,int x,int y,int w,int h,DWORD style){
            auto c=CreateWindowW(type,name,WS_CHILD|WS_VISIBLE|WS_TABSTOP|style,px(x),px(y),px(w),px(h),
                                  window,reinterpret_cast<HMENU>(INT_PTR(id)),GetModuleHandleW(nullptr),nullptr);
            SendMessageW(c,WM_SETFONT,reinterpret_cast<WPARAM>(regular),TRUE);
            return c;
        };
        route=control(L"COMBOBOX",L"",6,24,94,466,200,CBS_DROPDOWNLIST);
        for(auto name:{L"Offline and SDL gamepads",L"Windows Bluetooth",L"Dedicated USB   /   2357:0604",L"Dedicated USB   /   0BDA:8771",L"Two USB adapters   /   Joined Joy-Con 2"})
            SendMessageW(route,CB_ADDSTRING,0,reinterpret_cast<LPARAM>(name));
        SendMessageW(route,CB_SETCURSEL,0,0);
        source=control(L"COMBOBOX",L"",1,24,132,466,275,CBS_DROPDOWNLIST | WS_VSCROLL);
        profile=control(L"COMBOBOX",L"",5,24,318,466,140,CBS_DROPDOWNLIST);
        for(auto name:{L"Profile   /   Standard",L"Profile   /   Swap A and B, X and Y",L"Profile   /   15% stick dead zone"})
            SendMessageW(profile,CB_ADDSTRING,0,reinterpret_cast<LPARAM>(name));
        SendMessageW(profile,CB_SETCURSEL,0,0);
        int current=testing?0:read_state(false).mode;
        filter(0);
        if(current>3) {
            auto k=SendMessageW(source,CB_ADDSTRING,0,reinterpret_cast<LPARAM>(L"Attached Bluetooth session"));
            SendMessageW(source,CB_SETITEMDATA,k,count);
            SendMessageW(source,CB_SETCURSEL,k,0);
        } else SendMessageW(source,CB_SETCURSEL,current,0);
        start=control(L"BUTTON",L"Run simulation",2,24,366,180,38,BS_PUSHBUTTON);
        stop=control(L"BUTTON",L"Stop Core",3,214,366,133,38,BS_PUSHBUTTON);
        detach=control(L"BUTTON",L"Detach",4,357,366,133,38,BS_PUSHBUTTON);
        tick();
        if(!testing) SetTimer(window,1,500,nullptr);
    }
    ~Panel(){DeleteObject(regular);DeleteObject(headline);}
};
LRESULT CALLBACK dispatch(HWND window,UINT event,WPARAM w,LPARAM l) {
    auto p=reinterpret_cast<Panel*>(GetWindowLongPtrW(window,GWLP_USERDATA));
    if(event==WM_CREATE) {
        p=static_cast<Panel*>(reinterpret_cast<CREATESTRUCTW*>(l)->lpCreateParams);
        p->window=window;
        SetWindowLongPtrW(window,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(p));
        p->setup();
        return 0;
    }
    if(p) switch(event) {
    case WM_TIMER: p->tick();return 0;
    case WM_COMMAND:
        if(LOWORD(w)==6 && HIWORD(w)==CBN_SELCHANGE) {
            p->filter(int(SendMessageW(p->route,CB_GETCURSEL,0,0)));
            p->message.clear();p->tick();
        }
        if(LOWORD(w)==1 && HIWORD(w)==CBN_SELCHANGE) {p->message.clear();p->tick();}
        if(LOWORD(w)==2) p->begin();
        if(LOWORD(w)==3) p->end();
        if(LOWORD(w)==4) DestroyWindow(window);
        return 0;
    case WM_PAINT:{
        PAINTSTRUCT ps;
        auto dc=BeginPaint(window,&ps);
        p->draw(dc);
        EndPaint(window,&ps);
        return 0;
    }
    case WM_DESTROY: PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(window,event,w,l);
}
}
int WINAPI WinMain(HINSTANCE instance,HINSTANCE,LPSTR args,int) {
    Panel p;
    p.testing=std::string(args)=="--self-test";
    if(*args && !p.testing) {
        std::string_view arg(args);
        if(!arg.starts_with("--wait=")) return 2;
        DWORD pid=0;
        auto end=arg.data()+arg.size();
        auto parsed=std::from_chars(arg.data()+7,end,pid);
        if(parsed.ec!=std::errc() || parsed.ptr!=end || !pid) return 2;
        Handle prior(OpenProcess(SYNCHRONIZE,FALSE,pid),CloseHandle);
        if(prior && WaitForSingleObject(prior.get(),15000)!=WAIT_OBJECT_0)
            p.message=L"Dashboard shutdown is still pending. Wait before starting input.";
    }
    SetProcessDPIAware();
    WNDCLASSW wc{};
    wc.hInstance=instance;
    wc.lpszClassName=klass;
    wc.lpfnWndProc=dispatch;
    wc.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512));
    if(!RegisterClassW(&wc)) return 3;
    auto dpi=GetDpiForSystem();
    RECT r{0,0,MulDiv(515,dpi,96),MulDiv(428,dpi,96)};
    auto style=WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX|WS_CLIPCHILDREN;
    AdjustWindowRectEx(&r,style,FALSE,0);
    auto window=CreateWindowW(klass,title,style,CW_USEDEFAULT,CW_USEDEFAULT,r.right-r.left,r.bottom-r.top,
                              nullptr,nullptr,instance,&p);
    if(!window) return 4;
    if(p.testing) {
        auto dc=GetDC(window);
        p.draw(dc);
        ReleaseDC(window,dc);
        unsigned seen=0;
        for(int group=0;group<5;++group) {
            p.filter(group);
            for(int i=0;i<SendMessageW(p.source,CB_GETCOUNT,0,0);++i) {
                SendMessageW(p.source,CB_SETCURSEL,i,0);
                auto index=p.choice();
                if(index<0 || index>=Panel::count || seen&(1u<<index)) return 6;
                seen|=1u<<index;
            }
        }
        bool ok=seen==(1u<<Panel::count)-1 && SendMessageW(p.profile,CB_GETCOUNT,0,0)==3 && p.state.slots==5 && p.stop && IsWindowEnabled(p.stop) && !IsWindowEnabled(p.start);
        DestroyWindow(window);
        return ok?0:5;
    }
    ShowWindow(window,SW_SHOW);
    MSG msg{};
    while(GetMessageW(&msg,nullptr,0,0)>0) {
        if(!IsDialogMessageW(window,&msg)) {TranslateMessage(&msg);DispatchMessageW(&msg);}
    }
    return int(msg.wParam);
}
