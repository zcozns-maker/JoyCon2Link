// SPDX-License-Identifier: MIT
// UCL contributors. RTL8761BU epatch layout and transfer format checked against
// Google Bumble drivers/rtk.py. Only validates an already requested RAM upload.
#pragma once
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <vector>

namespace ucl {
class Realtek {
    using Bytes=std::vector<unsigned char>;
    Bytes image;
    unsigned index=0;
    static Bytes load(const std::filesystem::path& path) {
        std::ifstream file(path,std::ios::binary|std::ios::ate);
        if (!file || file.tellg()<=0 || file.tellg()>1024*1024) return {};
        Bytes data(static_cast<size_t>(file.tellg()));
        file.seekg(0);
        if(!file.read(reinterpret_cast<char*>(data.data()),data.size())) return {};
        return data;
    }
public:
    bool prepare(const std::filesystem::path& folder,unsigned rom) {
        image.clear();
        index=0;
        auto fw=load(folder/"rtl8761bu_fw.bin");
        auto cfg=load(folder/"rtl8761bu_config.bin");
        constexpr unsigned char trailer[]={14,1,0,0x51,4,0xfd,0x77};
        if(fw.size()<30 || !std::equal(fw.begin(),fw.begin()+8,"Realtech") ||
           !std::equal(trailer,trailer+7,fw.end()-7) || cfg.size()<6 ||
           cfg[0]!=0x55 || cfg[1]!=0xab || cfg[2]!=0x23 || cfg[3]!=0x87 ||
           cfg.size()!=6u+cfg[4]+256u*cfg[5]) return false;
        auto word=[&](size_t pos){return fw[pos]+256u*fw[pos+1];};
        unsigned count=word(12);
        if (!count || 14u+8*count>fw.size()-7) return false;
        for (unsigned i=0;i<count;++i) {
            if (word(14+2*i)!=rom+1) continue;
            size_t length=word(14+2*count+2*i);
            size_t pos=14+4*count+4*i;
            size_t start=word(pos)+65536ull*word(pos+2);
            if(length<4 || start<14+8*count || start+length>fw.size()-7) return false;
            image.assign(fw.begin()+start,fw.begin()+start+length-4);
            image.insert(image.end(),fw.begin()+8,fw.begin()+12);
            image.insert(image.end(),cfg.begin(),cfg.end());
            return image.size()<=128*252;
        }
        return false;
    }
    bool complete() const {return !image.empty() && index*252>=image.size();}
    Bytes next() const {
        size_t offset=index*252;
        if (offset>=image.size()) return {};
        bool last=offset+252>=image.size();
        Bytes pkt{1,0x20,0xfc,253,static_cast<unsigned char>(index|(last?128:0))};
        pkt.resize(257);
        std::copy_n(image.begin()+offset,std::min<size_t>(252,image.size()-offset),pkt.begin()+5);
        return pkt;
    }
    bool accept(const Bytes& packet) {
        if(packet.empty() || packet!=next()) return false;
        ++index;
        return true;
    }
};
}
