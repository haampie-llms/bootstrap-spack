/* SPDX-License-Identifier: MIT
 *
 * patch FILE...: apply unified diffs to the files in the current directory.
 *
 * This is compiled by tcc_cc, before there is a C library or an actual patch program. File names
 * lose their first component. Hunks have to match exactly, at the line they specify. Files can be
 * created, in existing directories, but not deleted. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

char *diff;     /* what remains of the diff */
char *source;   /* what remains of the file that is patched */
char *result;   /* the patched file */
int result_size;
int line;       /* number of the first line in source */

void fail(char *message, char *name)
{
    write(2, "patch: ", 7);
    write(2, message, strlen(message));
    write(2, name, strlen(name));
    write(2, "\n", 1);
    exit(1);
}

/* The contents of a file, with a terminating zero */
char *read_file(char *name, int *size)
{
    char *data;
    int fd = open(name, O_RDONLY, 0);
    if (fd < 0)
        fail("cannot open ", name);
    *size = lseek(fd, 0, SEEK_END);
    lseek(fd, 0, SEEK_SET);
    data = malloc(*size + 1);
    if (read(fd, data, *size) != *size)
        fail("cannot read ", name);
    data[*size] = 0;
    close(fd);
    return data;
}

/* Length of a line, including the newline */
int line_length(char *s)
{
    int n = 0;
    while (s[n] != 0) {
        n = n + 1;
        if (s[n - 1] == '\n')
            return n;
    }
    return n;
}

int starts_with(char *s, char *prefix)
{
    return strncmp(s, prefix, strlen(prefix)) == 0;
}

void next_diff_line(void)
{
    diff = diff + line_length(diff);
}

/* The number at s, or 1 if there is none: the count in "@@ -1 +1 @@" is optional */
int number(char *s)
{
    int n = 0;
    if (*s < '0' || *s > '9')
        return 1;
    while (*s >= '0' && *s <= '9') {
        n = n * 10 + (*s - '0');
        s = s + 1;
    }
    return n;
}

char *skip_number(char *s)
{
    while (*s >= '0' && *s <= '9')
        s = s + 1;
    return s;
}

void output(char *s, int n)
{
    memcpy(result + result_size, s, n);
    result_size = result_size + n;
}

/* Source lines are either kept or deleted */
void source_line(int keep)
{
    int n = line_length(source);
    if (keep)
        output(source, n);
    source = source + n;
    line = line + 1;
}

void apply_hunk(char *name)
{
    char *p;
    int start, old_count, new_count, n;

    p = diff + 4;
    start = number(p);
    p = skip_number(p);
    old_count = 1;
    if (*p == ',') {
        old_count = number(p + 1);
        p = skip_number(p + 1);
    }
    p = p + 2; /* " +" */
    p = skip_number(p);
    new_count = 1;
    if (*p == ',')
        new_count = number(p + 1);
    next_diff_line();

    /* Without old lines, it is the line after which to insert */
    if (old_count == 0)
        start = start + 1;
    if (start < line)
        fail("hunks are not in order: ", name);
    while (line < start) {
        if (*source == 0)
            fail("hunk is after the end of ", name);
        source_line(1);
    }

    while (old_count > 0 || new_count > 0) {
        n = line_length(diff);
        if (*diff == '+') {
            output(diff + 1, n - 1);
            new_count = new_count - 1;
        } else if (*diff == '-' || *diff == ' ') {
            if (line_length(source) != n - 1)
                fail("hunk does not match ", name);
            if (memcmp(source, diff + 1, n - 1) != 0)
                fail("hunk does not match ", name);
            old_count = old_count - 1;
            if (*diff == ' ')
                new_count = new_count - 1;
            source_line(*diff == ' ');
        } else {
            fail("invalid hunk for ", name);
        }
        next_diff_line();
    }
    if (old_count != 0 || new_count != 0)
        fail("wrong line count in hunk for ", name);
}

void patch_file(int diff_size)
{
    char *name;
    int size, n, fd;

    /* --- a/name or /dev/null, then +++ b/name */
    if (starts_with(diff, "--- /dev/null")) {
        source = "";
        size = 0;
    } else {
        source = 0;
    }
    next_diff_line();
    if (!starts_with(diff, "+++ "))
        fail("expected +++", "");
    /* There can be a tab and a date after the name */
    n = 0;
    while (diff[4 + n] != 0 && diff[4 + n] != '\t' && diff[4 + n] != '\n')
        n = n + 1;
    name = malloc(n + 1);
    memcpy(name, diff + 4, n);
    name[n] = 0;
    next_diff_line();
    while (*name != '/') {
        if (*name == 0)
            fail("no directory in file name", "");
        name = name + 1;
    }
    name = name + 1;
    if (source == 0)
        source = read_file(name, &size);

    result = malloc(size + diff_size);
    result_size = 0;
    line = 1;
    while (starts_with(diff, "@@ -"))
        apply_hunk(name);
    while (*source != 0)
        source_line(1);

    fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 420); /* 0644 */
    if (fd < 0)
        fail("cannot create ", name);
    if (write(fd, result, result_size) != result_size)
        fail("cannot write ", name);
    close(fd);
}

int main(int argc, char **argv)
{
    int i, size;
    for (i = 1; i < argc; i++) {
        diff = read_file(argv[i], &size);
        /* The text before the first file is a description */
        while (*diff != 0) {
            if (starts_with(diff, "--- "))
                patch_file(size);
            else
                next_diff_line();
        }
    }
    return 0;
}
