// FilmLab floating editor. Keep the renderer in its own process, outside Resolve.
#import <AppKit/AppKit.h>
#import <WebKit/WebKit.h>

static BOOL localURL(NSURL *url) {
    return [url.scheme isEqual:@"http"] && [url.host isEqual:@"127.0.0.1"] &&
           !url.user && !url.password && url.port.integerValue > 0 &&
           url.port.integerValue <= 65535 && [url.path isEqual:@"/"];
}

@interface FilmLabWindow : NSObject <WKNavigationDelegate, WKUIDelegate, NSWindowDelegate>
@property(nonatomic, strong) NSURL *url;
@property(nonatomic, strong) NSPanel *panel;
@property(nonatomic) BOOL failed;
@end

@implementation FilmLabWindow
- (void)webView:(WKWebView *)view decidePolicyForNavigationAction:(WKNavigationAction *)action
    decisionHandler:(void (^)(WKNavigationActionPolicy))reply {
    NSURL *url = action.request.URL;
    BOOL allowed = action.targetFrame.isMainFrame && localURL(url) &&
                   [url.port isEqual:self.url.port];
    reply(allowed ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel);
}

- (void)webView:(WKWebView *)view runOpenPanelWithParameters:(WKOpenPanelParameters *)parameters
    initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(NSArray<NSURL *> *))reply {
    if (!frame.mainFrame || !localURL(view.URL)) { reply(nil); return; }
    NSOpenPanel *picker = [NSOpenPanel openPanel];
    picker.allowsMultipleSelection = NO;
    [picker beginSheetModalForWindow:self.panel completionHandler:^(NSModalResponse result) {
        reply(result == NSModalResponseOK ? picker.URLs : nil);
    }];
}

- (void)windowWillClose:(NSNotification *)note {
    [NSApp stop:nil];
    [NSApp postEvent:[NSEvent otherEventWithType:NSEventTypeApplicationDefined location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0 context:nil subtype:0 data1:0 data2:0] atStart:NO];
}

- (void)webView:(WKWebView *)view didFailProvisionalNavigation:(WKNavigation *)nav
    withError:(NSError *)error {
    if (error.code == NSURLErrorCancelled) return;
    self.failed = YES;
    [self.panel close];
}

- (void)webView:(WKWebView *)view didFailNavigation:(WKNavigation *)nav
    withError:(NSError *)error {
    [self webView:view didFailProvisionalNavigation:nav withError:error];
}

- (void)webViewWebContentProcessDidTerminate:(WKWebView *)view {
    self.failed = YES;
    [self.panel close];
}

- (void)show {
    NSRect screen = NSScreen.mainScreen.visibleFrame;
    NSRect rect = NSMakeRect(0, 0, MIN(1060, screen.size.width * .9),
                                  MIN(780, screen.size.height * .88));
    self.panel = [[NSPanel alloc] initWithContentRect:rect
        styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskResizable | NSWindowStyleMaskClosable
        backing:NSBackingStoreBuffered defer:NO];
    self.panel.delegate = self;
    self.panel.releasedWhenClosed = NO;
    self.panel.title = ([self.url.fragment isEqual:@"stock"] || [self.url.fragment isEqual:@"print"]) ? @"Film Stock Editor" : @"FilmLab";
    self.panel.floatingPanel = YES;
    self.panel.hidesOnDeactivate = NO;
    self.panel.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces |
                                    NSWindowCollectionBehaviorFullScreenAuxiliary;
    self.panel.contentMinSize = NSMakeSize(550, 400);
    self.panel.appearance = [NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    [self.panel center];
    WKWebViewConfiguration *config = [WKWebViewConfiguration new];
    config.websiteDataStore = WKWebsiteDataStore.nonPersistentDataStore;
    WKWebView *view = [[WKWebView alloc] initWithFrame:rect configuration:config];
    view.navigationDelegate = self;
    view.UIDelegate = self;
    self.panel.contentView = view;
    [view loadRequest:[NSURLRequest requestWithURL:self.url]];
    [self.panel makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 2) return 2;
        NSURL *url = [NSURL URLWithString:[NSString stringWithUTF8String:argv[1]]];
        if (!localURL(url)) return 2;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        FilmLabWindow *window = [FilmLabWindow new];
        window.url = url;
        [window show];
        [NSApp run];
        return window.failed ? 1 : 0;
    }
}
