#import <Cocoa/Cocoa.h>
#import <unistd.h>
int main(int argc, const char *argv[]) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        NSAlert *dialog = [[NSAlert alloc] init];
        dialog.messageText = @"Connect to ASTRA Core";
        NSString *prompt = argc > 1 ? [NSString stringWithUTF8String:argv[1]] : @"Ubuntu password";
        dialog.informativeText = [NSString stringWithFormat:@"%@\n\nEnter your Ubuntu password here. It is sent directly to SSH, never saved or shown in chat.", prompt];
        [dialog addButtonWithTitle:@"Connect"];
        [dialog addButtonWithTitle:@"Cancel"];
        NSSecureTextField *field = [[NSSecureTextField alloc] initWithFrame:NSMakeRect(0, 0, 340, 26)];
        dialog.accessoryView = field;
        dialog.window.initialFirstResponder = field;
        [NSApp activateIgnoringOtherApps:YES];
        if ([dialog runModal] != NSAlertFirstButtonReturn) return 1;
        NSData *value = [field.stringValue dataUsingEncoding:NSUTF8StringEncoding];
        if (!value.length) return 1;
        write(STDOUT_FILENO, value.bytes, value.length);
        write(STDOUT_FILENO, "\n", 1);
        field.stringValue = @"";
        return 0;
    }
}
