// SPDX-License-Identifier: MIT
// UCL contributors. Per-user Windows DPAPI, separate from dashboard settings.
// Only an explicitly confirmed controller and its host may be remembered.
#pragma once
#include <wincrypt.h>
#include "native_join.hpp"
namespace ucl::join {
constexpr auto path=L"Software\\UCL\\NativeBLE";
inline const wchar_t* name(Role role) {
    return role==Role::Left?L"Left":role==Role::Right?L"Right":L"Pro";
}
struct Record {Address tag,host,peer,role;};
inline bool save(Role role,Address host,Address peer,const wchar_t* key=path,unsigned kind=0) {
    if(kind>1||!valid(host)||!valid(peer)||host==peer) return false;
    Record rec{0x55434c35,host,peer,Address(role)+(Address(kind)<<8)};
    DATA_BLOB raw{sizeof rec,reinterpret_cast<BYTE*>(&rec)},sealed{};
    if(!CryptProtectData(&raw,nullptr,nullptr,nullptr,nullptr,CRYPTPROTECT_UI_FORBIDDEN,&sealed)) return false;
    auto err=RegSetKeyValueW(HKEY_CURRENT_USER,key,name(role),REG_BINARY,sealed.pbData,sealed.cbData);
    LocalFree(sealed.pbData);
    return err==ERROR_SUCCESS;
}
inline Address load(Role role,Address host,const wchar_t* key=path,unsigned* kind=nullptr) {
    BYTE buf[4096]{};
    DWORD n=sizeof buf;
    if(RegGetValueW(HKEY_CURRENT_USER,key,name(role),RRF_RT_REG_BINARY,nullptr,buf,&n)!=ERROR_SUCCESS) return 0;
    DATA_BLOB sealed{n,buf},raw{};
    if(!CryptUnprotectData(&sealed,nullptr,nullptr,nullptr,nullptr,CRYPTPROTECT_UI_FORBIDDEN,&raw)) return 0;
    Record rec{};
    if(raw.cbData==sizeof rec) std::memcpy(&rec,raw.pbData,sizeof rec);
    SecureZeroMemory(raw.pbData,raw.cbData);
    LocalFree(raw.pbData);
    if(kind) *kind=unsigned(rec.role>>8);
    return rec.tag==0x55434c35 && (rec.role>>8)<=unsigned(kind!=nullptr) && (rec.role&255)==Address(role) && valid(host) && host==rec.host &&
           valid(rec.peer) && rec.peer!=host ? rec.peer:0;
}
inline bool forget(const wchar_t* key=path) {
    bool ok=true;
    for(auto role:{Role::Left,Role::Right,Role::Pro}) {
        auto err=RegDeleteKeyValueW(HKEY_CURRENT_USER,key,name(role));
        if(err!=ERROR_SUCCESS && err!=ERROR_FILE_NOT_FOUND && err!=ERROR_PATH_NOT_FOUND) ok=false;
    }
    return ok;
}
}
