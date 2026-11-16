// Only the platform log/export headers are supplied by this host harness.
// The module entry and its model evaluation are the actual generated sources.
extern "C" int TEST_MODULE_MAIN(int argc, char** argv);
int main() {
    char name[] = "model", start[] = "start", status[] = "status", stop[] = "stop";
    char* command[] = {name, start};
    if (TEST_MODULE_MAIN(2, command)) return 1;
    command[1] = status;
    if (TEST_MODULE_MAIN(2, command)) return 2;
    command[1] = stop;
    return TEST_MODULE_MAIN(2, command);
}
