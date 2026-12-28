"""Create a new project from the native four-layer template on macOS."""
from pathlib import Path
import os, sys, subprocess, time
sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
os.environ['RESOLVE_SCRIPT_LIB']='/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so'
import DaVinciResolveScript as d

def create(r,name):
    template=Path(__file__).resolve().with_name('CHROMA Four Layers.drp')
    m=r.GetProjectManager()
    if not name or name in m.GetProjectListInCurrentFolder():
        raise SystemExit('Choose a new, unused project name.')
    if not template.is_file():
        raise SystemExit('Keep the DRP beside the launcher.')
    current=m.GetCurrentProject()
    if current:
        root=current.GetMediaPool().GetRootFolder()
    if current and (current.GetName()!='Untitled Project' or current.GetName() in m.GetProjectListInCurrentFolder()
                    or current.GetTimelineCount() or root.GetClipList() or root.GetSubFolderList()
                    or any(a.GetStills() for a in current.GetGallery().GetGalleryStillAlbums())):
        raise SystemExit('Save and close the current project first. Run this from Project Manager.')
    if not m.ImportProject(str(template),name):
        raise SystemExit('Resolve could not import the template. Check the selected project library.')
    p=m.LoadProject(name)
    if not p or p.GetSetting('nodeStackLayers')!='4' or p.GetTimelineCount()!=0:
        raise SystemExit('Check the imported project in Project Manager.')
    gal=p.GetGallery()
    if not any(gal.GetAlbumName(a)=='CHROMA Masters' and len(a.GetStills())==12 for a in gal.GetGalleryStillAlbums()):
        raise SystemExit('Check the CHROMA Masters still album.')
    r.OpenPage('media')
    print('Ready',p.GetName())
    return p

if __name__=='__main__':
    for _ in range(90):
        r=d.scriptapp('Resolve')
        if r and r.GetProjectManager():break
        time.sleep(1)
    else:raise SystemExit('Resolve scripting is unavailable. Import the DRP from Project Manager.')
    response=subprocess.run(['osascript','-e','text returned of (display dialog "Name your new four-layer project" default answer "CHROMA Session" with title "New CHROMA Project")'],capture_output=True,text=True)
    if response.returncode==0:create(r,response.stdout.strip())
