// Native same-volume move and recoverable Trash for macOS. No delete fallback.
#import <Foundation/Foundation.h>
int main(int argc,char **argv) {
    @autoreleasepool {
        if(argc!=3 && argc!=4) return 2;
        NSFileManager *fm=NSFileManager.defaultManager;
        NSError *error=nil;
        NSURL *src=[NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[2]]];
        if(argc==4 && !strcmp(argv[1],"move")) {
            NSURL *dst=[NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[3]]];
            if([fm fileExistsAtPath:dst.path]) return 2;
            if([fm moveItemAtURL:src toURL:dst error:&error]) return 0;
        } else if(argc==3 && !strcmp(argv[1],"trash")) {
            NSURL *dst=nil;
            if([fm trashItemAtURL:src resultingItemURL:&dst error:&error]) {
                puts(dst ? dst.path.fileSystemRepresentation : "TRASHED");
                return 0;
            }
        } else return 2;
        fprintf(stderr,"%s\n",error.description.UTF8String);
        return 1;
    }
}
