// Quien manda los avisos de Zonda en Mac. Es una app aparte, adentro de Zonda.app (la compila instalar.sh), porque macOS
// le pone a cada aviso el nombre y el ícono de la app que lo manda, y Zonda corre dentro de Python.
//
//   avisos estado                                sin-pedir, sin-permiso, permitido o apagado (dijiste que no, o lo sacaste)
//   avisos permiso                               se lo pide a macOS y espera la respuesta
//   avisos avisar TITULO TEXTO GRUPO PROYECTO    sale con 0 si lo mandó, 3 sin permiso, 4 si los apagaste, 1 si falló
//
// Al tocar un aviso, macOS vuelve a abrir esta app y le dice cuál fue: ella abre Zonda con «--ir-a PROYECTO» y termina.
// La usa zonda/avisos_mac.py.
#import <AppKit/AppKit.h>
#import <UserNotifications/UserNotifications.h>

enum { MANDADO = 0, FALLO = 1, SIN_PERMISO = 3, APAGADO = 4 };
static NSString *const YA_CONTESTASTE = @"ya-contestaste";  // en las preferencias de esta app
static BOOL abriendo = NO;                                  // tocaste un aviso y todavía se está abriendo Zonda

static void terminar(int codigo, double segundos) {
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(segundos * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
        if (!abriendo) exit(codigo);
    });
}

static void anotar_que_contestaste(void) {
    [NSUserDefaults.standardUserDefaults setBool:YES forKey:YA_CONTESTASTE];
    [NSUserDefaults.standardUserDefaults synchronize];  // enseguida se termina
}

static NSString *leer_estado(UNNotificationSettings *s) {
    if (s.authorizationStatus == UNAuthorizationStatusNotDetermined) return @"sin-pedir";
    if (s.authorizationStatus == UNAuthorizationStatusDenied)  // también mientras el pedido está sin contestar
        return [NSUserDefaults.standardUserDefaults boolForKey:YA_CONTESTASTE] ? @"apagado" : @"sin-permiso";
    anotar_que_contestaste();
    return @"permitido";
}

@interface Avisos : NSObject <NSApplicationDelegate, UNUserNotificationCenterDelegate>
@end

@implementation Avisos
- (void)applicationWillFinishLaunching:(NSNotification *)n {
    UNUserNotificationCenter.currentNotificationCenter.delegate = self;  // antes de terminar de abrir, o se pierde el toque
}

- (void)applicationDidFinishLaunching:(NSNotification *)n {
    UNUserNotificationCenter *centro = UNUserNotificationCenter.currentNotificationCenter;
    NSArray<NSString *> *args = NSProcessInfo.processInfo.arguments;
    NSString *que = args.count > 1 ? args[1] : @"";
    if ([que isEqual:@"estado"]) {
        [self decirEstado];
    } else if ([que isEqual:@"permiso"]) {
        [self pedirPermiso];
    } else if ([que isEqual:@"avisar"] && args.count == 6) {
        [centro getNotificationSettingsWithCompletionHandler:^(UNNotificationSettings *s) {
            NSString *estado = leer_estado(s);
            if (![estado isEqual:@"permitido"]) exit([estado isEqual:@"apagado"] ? APAGADO : SIN_PERMISO);
            [self mandar:args[2] texto:args[3] grupo:args[4] proyecto:args[5]];
        }];
    } else {
        terminar(MANDADO, 5);  // la abrió macOS porque tocaste un aviso: enseguida llega cuál
    }
}

// macOS contesta recién cuando eliges: si el pedido se va solo, sigue esperando. Así un «No permitir» no se confunde con
// no haberlo visto. Si ya se había pedido contesta enseguida, y eso no cuenta como una respuesta tuya.
- (void)pedirPermiso {
    UNUserNotificationCenter *centro = UNUserNotificationCenter.currentNotificationCenter;
    [centro getNotificationSettingsWithCompletionHandler:^(UNNotificationSettings *antes) {
        BOOL pregunta = antes.authorizationStatus == UNAuthorizationStatusNotDetermined;
        if (pregunta) {  // si macOS se olvidó de lo que habías contestado, acá también: si no, parecería que ya dijiste que no
            [NSUserDefaults.standardUserDefaults removeObjectForKey:YA_CONTESTASTE];
            [NSUserDefaults.standardUserDefaults synchronize];  // mientras esperas, otro proceso pregunta por el estado
        }
        [centro requestAuthorizationWithOptions:UNAuthorizationOptionAlert | UNAuthorizationOptionSound
                              completionHandler:^(BOOL si, NSError *error) {
                                  if (pregunta && !si) anotar_que_contestaste();
                                  [self decirEstado];
                              }];
    }];
}

- (void)decirEstado {
    [UNUserNotificationCenter.currentNotificationCenter
        getNotificationSettingsWithCompletionHandler:^(UNNotificationSettings *s) {
            puts(leer_estado(s).UTF8String);
            exit(0);
        }];
}

- (void)mandar:(NSString *)titulo texto:(NSString *)texto grupo:(NSString *)grupo proyecto:(NSString *)proyecto {
    UNMutableNotificationContent *aviso = [UNMutableNotificationContent new];
    aviso.title = titulo;
    aviso.body = texto;
    aviso.userInfo = @{@"proyecto" : proyecto};
    // Con el mismo identificador, el nuevo reemplaza al anterior: uno por proyecto, no una pila
    NSString *cual = grupo.length ? grupo : NSUUID.UUID.UUIDString;
    [UNUserNotificationCenter.currentNotificationCenter
        addNotificationRequest:[UNNotificationRequest requestWithIdentifier:cual content:aviso trigger:nil]
         withCompletionHandler:^(NSError *error) {
             if (error) fprintf(stderr, "%s\n", error.description.UTF8String);
             terminar(error ? FALLO : MANDADO, 0.3);
         }];
}

- (void)userNotificationCenter:(UNUserNotificationCenter *)centro
       willPresentNotification:(UNNotification *)n
         withCompletionHandler:(void (^)(UNNotificationPresentationOptions))listo {
    listo(UNNotificationPresentationOptionBanner | UNNotificationPresentationOptionList);
}

- (void)userNotificationCenter:(UNUserNotificationCenter *)centro
    didReceiveNotificationResponse:(UNNotificationResponse *)respuesta
             withCompletionHandler:(void (^)(void))listo {
    abriendo = YES;
    listo();
    NSString *proyecto = respuesta.notification.request.content.userInfo[@"proyecto"];
    NSURL *zonda = NSBundle.mainBundle.bundleURL;  // …/Zonda.app/Contents/Helpers/Zonda.app
    for (int i = 0; i < 3; i++) zonda = zonda.URLByDeletingLastPathComponent;
    NSWorkspaceOpenConfiguration *como = [NSWorkspaceOpenConfiguration configuration];
    como.createsNewApplicationInstance = YES;  // la nueva llama a la que ya estaba y termina (zonda/unica.py)
    if (proyecto.length) como.arguments = @[ @"--ir-a", proyecto ];
    [NSWorkspace.sharedWorkspace openApplicationAtURL:zonda
                                        configuration:como
                                    completionHandler:^(NSRunningApplication *app, NSError *error) {
                                        if (error) NSLog(@"no pude abrir %@: %@", zonda.path, error);
                                        exit(error ? FALLO : 0);
                                    }];
}
@end

int main(void) {
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        Avisos *avisos = [Avisos new];
        app.delegate = avisos;
        [app setActivationPolicy:NSApplicationActivationPolicyAccessory];  // sin ícono en el Dock
        [app run];
    }
    return 0;
}
