#!/usr/bin/env python
# -*- coding: utf-8 -*-
# texteditwx.py
# by Yukiharu Iwamoto
# 2026/12/2 6:36:37 PM

version = "2026/12/2 6:36:37 PM"

import sys

# Maximaの場所
if sys.platform == "win32":  # windowsの場合
    import glob

    maxima_location = glob.glob(r"C:\maxima*\bin\maxima.bat")[0]
else:  # mac, linuxの場合
    maxima_location = "maxima"

import os

languages = os.environ.get("LANG")
# languages = ['en']
# languages = ['ja']

import re
import wx  # python3 -> pip install wxPython, python 2 -> pip install wxPython==4.1.0
import wx.grid
import platform
import gettext
import codecs
from datetime import datetime
import pyperclip  # pip install pyperclip
import requests
import zenhan
import ast
import webbrowser

if sys.platform != "darwin":
    import locale  # required for a format '%p' (AM/PM) in strftime


def decode_if_necessary(s):
    return (
        s.decode("CP932" if sys.platform == "win32" else "UTF-8")
        if sys.version_info.major <= 2 and type(s) is str
        else s
    )


def encode_if_necessary(s):
    return (
        s.encode("CP932" if sys.platform == "win32" else "UTF-8")
        if sys.version_info.major <= 2 and type(s) is unicode
        else s
    )


# How to make translation
# (1) mkdir -p locale/en/LC_MESSAGES
# (2) If you already have old locale/en/LC_MESSAGES/messages.po, rename it by following command:
#     mv locale/en/LC_MESSAGES/messages.po locale/en/LC_MESSAGES/messages.po.old
# (3) xgettext -o locale/messages.pot texteditwx.py && msginit --locale=en --input=locale/messages.pot --output-file=locale/en/LC_MESSAGES/messages.po
# (4) If you did not skip the step (2), merge files by following command:
#     msgmerge locale/en/LC_MESSAGES/messages.po.old locale/en/LC_MESSAGES/messages.po --output-file=locale/en/LC_MESSAGES/messages.po
#     rm locale/en/LC_MESSAGES/messages.po.old
# (5) Edit locale/en/LC_MESSAGES/messages.po
# (6) msgfmt -o locale/en/LC_MESSAGES/messages.mo locale/en/LC_MESSAGES/messages.po
#     - Reverse opetration can be done by 'msgunfmt'
gettext.translation(
    domain="messages",
    localedir=os.path.join(
        os.path.dirname(os.path.realpath(decode_if_necessary(__file__))), "locale"
    ),
    languages=languages,
    fallback=True,
).install()

if sys.platform == "darwin":
    import unicodedata


def get_file_from_google_drive(file_id):
    r = requests.get(
        "https://drive.google.com/uc", params={"export": "download", "id": file_id}
    )
    if r.ok:
        if b"Google Drive - Virus scan warning" in r.content:
            cookies = r.cookies.get_dict()
            if cookies:
                for k in cookies.keys():
                    if k.startswith("download_warning_"):
                        code = cookies[k]
                        break
            else:  # https://github.com/wkentaro/gdown/blob/1bf9e20442a0df57eec3e75a15ef4115dbec9b2f/gdown/download.py#L32
                m = re.search(
                    b'id="downloadForm" action=".+?&amp;confirm=(.+?)"', r.content
                )
                if m:
                    code = m[1]
                else:
                    m = re.search(b'&amp;confirm=t&amp;uuid=(.+?)"', r.content)
                    if m:
                        code = m[1]
            r = requests.get(
                "https://drive.google.com/uc",
                params={"export": "download", "confirm": code, "id": file_id},
                cookies=cookies,
            )
            if not r.ok:
                return None
        return (
            r.content,
            r.apparent_encoding,
        )  # type(r.content) = str (Python 2); bytes (Python 3)
    else:
        return None


def get_file_from_github_public(user, repository, branch, file_path):
    r = requests.get(
        "https://raw.githubusercontent.com/"
        + user
        + "/"
        + repository
        + "/"
        + branch
        + "/"
        + file_path
    )
    if r.ok:
        return (
            r.content,
            r.apparent_encoding,
        )  # type(r.content) = str (Python 2); bytes (Python 3)
    else:
        return None


def time_str_a_is_newer_than_b(a, b):
    reg = re.compile(
        r"([0-9]+)\s*[/\-]\s*([0-9]+)\s*[/\-]\s*([0-9]+)\s+([0-9]+)\s*:\s*([0-9]+)\s*(?::\s*([0-9]+)\s*)?([AaPp][Mm])*"
    )
    ra = reg.search(a)
    rb = reg.search(b)
    if ra is None or rb is None:
        return False
    time_a = [int(i) if i is not None else 0 for i in ra.groups()[:-1]]
    time_b = [int(i) if i is not None else 0 for i in rb.groups()[:-1]]
    # year, month, date, hour, minute, second, AM/PM
    if ra.groups()[-1] is not None and ra.groups()[-1].upper() == "PM":
        time_a[3] += 12
    if rb.groups()[-1] is not None and rb.groups()[-1].upper() == "PM":
        time_b[3] += 12
    return time_a > time_b


def correct_file_name_in_unicode(file_name):
    if sys.version_info.major <= 2 and type(file_name) is str:
        file_name = file_name.decode("UTF-8")
    if file_name == "":
        return ""
    file_name = os.path.normpath(file_name.strip())
    if sys.platform == "darwin":
        # 濁点なし文字と濁点に分離されている文字->濁点付きの文字
        file_name = unicodedata.normalize("NFC", file_name)
    elif sys.platform == "win32":
        # os.path.normpath should be done prior to replace(os.sep, os.altsep)
        file_name = file_name.replace(os.sep, os.altsep)
    elif file_name.startswith("file:"):
        file_name = file_name[5:]
    return file_name  # unicode


def str_diff(str1, str2):
    if str1 == "" or str2 == "":
        return [0, str1, str2]
    l1 = len(str1)
    l2 = len(str2)
    i = 0
    while str1[i] == str2[i]:
        i += 1
        if i == l1:
            return [i, "", str2[i:]]
        elif i == l2:
            return [i, str1[i:], ""]
    j = -1
    while str1[j] == str2[j]:
        if l1 + j == i:
            return [i, "", str2[i:j]]
        elif l2 + j == i:
            return [i, str1[i:j], ""]
        j -= 1
    j += 1
    return [i, str1[i : l1 + j], str2[i : l2 + j]]  # j < 0


def str_range_between(string, selection, parentheses):
    # example of parentheses: (('(', ')'), ('{', '}'), ('[', ']'))
    if not isinstance(parentheses[0], (tuple, list)):
        parentheses = (parentheses,)
    w = max([max(len(i[0] or ""), len(i[1] or "")) for i in parentheses])
    l0 = selection[0] - 1
    pair = None
    stack = []
    while (
        l0 >= 0
    ):  # 左に移動して，かっこの始まりを見つけて対応する終わりをpairに格納する．
        s = string[l0 : l0 + w]  # はみ出した範囲のぶんは空文字になる．
        p0 = next((i[0] for i in parentheses if s.startswith(i[1])), None)
        if p0 is not None:
            stack.append(p0)
        else:
            p = next((i for i in parentheses if s.startswith(i[0])), None)
            if p is not None:
                if len(stack) == 0:
                    pair = p[1]
                    break
                elif stack[-1] == p[0]:
                    del stack[-1]
        l0 -= 1
    if pair is None:
        return None
    stack = []
    l1 = selection[1]
    while l1 < len(string):
        s = string[l1 : l1 + w]  # はみ出した範囲のぶんは空文字になる．
        p1 = next((i[1] for i in parentheses if s.startswith(i[0])), None)
        if p1 is not None:
            stack.append(p1)
        else:
            p = next((i for i in parentheses if s.startswith(i[1])), None)
            if p is not None:
                if len(stack) == 0:
                    if pair == p[1]:
                        return [l0, l1 + len(pair)]
                    else:
                        return None
                elif stack[-1] == p[1]:
                    del stack[-1]
        l1 += 1
    return None


def str_levels(
    string, parentheses=None, literals=None, literal_escape="", line_comments=None
):
    # example of parentheses: (('(', ')'), ('{', '}'), ('[', ']'))
    # example of literals: (('"', '"'), ("'", "'"))
    # example of line_comments: ('#',  "//")
    # example of literal_escape: '\\'
    if parentheses is None:
        parentheses = tuple()
    elif not isinstance(parentheses[0], (tuple, list)):
        parentheses = (parentheses,)
    if literals is None:
        literals = tuple()
    elif not isinstance(literals[0], (tuple, list)):
        literals = (literals,)
    if line_comments is None:
        line_comments = tuple()
    elif not isinstance(line_comments, (tuple, list)):
        line_comments = (line_comments,)
    w = max(
        max([max(len(i[0]), len(i[1])) for i in parentheses + literals]),
        max([len(i) for i in line_comments]),
        len(literal_escape),
    )

    def str_levels_local(parentheses, literals, line_comments, index, level):
        start = index
        levels = []
        while index < len(string):
            s = string[index : index + w]  # はみ出した範囲のぶんは空文字になる
            old_index = index
            for i in line_comments:
                if s.startswith(i):
                    if start != index:
                        levels.append([start, index, level])
                    while index < len(string):
                        index += 1
                        s = string[
                            index : index + w
                        ]  # はみ出した範囲のぶんは空文字になる
                        if s.startswith("\n") or s.startswith("\r"):
                            index += 1
                            break
                    levels.append([old_index, index, level + 1])
                    start = index  # levelsに追加したのでstartを更新
            for i in literals:
                if i[0] is not None and s.startswith(i[0]):
                    if start != index:
                        levels.append([start, index, level])
                    index += len(i[0])
                    if index == len(string):
                        levels.append([old_index, index, level + 1])
                    else:
                        l, index = str_levels_local(
                            (), ((None, i[1]),), (), index, level + 1
                        )
                        l[0][0] = old_index  # 先頭のstartを修正
                        levels.extend(l)
                    start = index  # levelsに追加したのでstartを更新
                elif s.startswith(literal_escape):
                    index += len(literal_escape) + 1
                elif s.startswith(i[1]):
                    index += len(i[1])
                    if (
                        level > 0
                    ):  # レベル0なら始まりが見つからずに，いきなり終わりが見つかったことになる
                        levels.append([start, index, level])
                        return levels, index
            for i in parentheses:
                if i[0] is not None and s.startswith(i[0]):
                    if start != index:
                        levels.append([start, index, level])
                    p_start = index  # 「かっこ始まり文字列」先頭のインデックス
                    index += len(i[0])
                    p_end = index  # 「かっこ始まり文字列」末尾のインデックス
                    if index == len(string):
                        levels.append([old_index, index, level + 1])
                    else:
                        l, index = str_levels_local(
                            parentheses, literals, line_comments, index, level + 1
                        )
                        if l[0][2] == level + 1:  # 先頭のstartを修正
                            l[0][0] = old_index
                        else:  # 「かっこ始まり文字列」の直後でレベルが変わった場合，「かっこ始まり文字列」の領域を追加する
                            levels.append([p_start, p_end, level + 1])
                        levels.extend(l)
                    start = index  # levelsに追加したのでstartを更新
                elif s.startswith(i[1]):
                    index += len(i[1])
                    if (
                        level > 0
                    ):  # レベル0なら始まりが見つからずに，いきなり終わりが見つかったことになる
                        levels.append([start, index, level])
                        return levels, index
            if old_index == index:
                index += 1
        if start != index:
            levels.append([start, index, level])
        return levels, index

    return str_levels_local(parentheses, literals, line_comments, index=0, level=0)[0]


def line_numbered_str(string, head=True, prefix="", suffix=": "):
    s_has_lf_in_last_line = string.endswith("\n")
    s_has_cr = string.find("\r") != -1
    lines = string.replace("\r", "").split("\n")
    n = len(lines)
    if s_has_lf_in_last_line:
        n += 1
    n = len(str(n))
    s = ""
    r = "\r\n" if s_has_cr else "\n"
    if head:
        for i, line in enumerate(lines, start=1):
            s += f"{prefix}{i:{n}d}{suffix}{line}{r}"
    else:
        for i, line in enumerate(lines, start=1):
            s += f"{line}{prefix}{i:{n}d}{suffix}{r}"
    if not s_has_lf_in_last_line:
        s = s[: -len(r)]
    return s


def now_string():
    now = datetime.now()
    return (
        f"{now.year}/{now.month}/{now.day} "
        f"{12 - (24 - now.hour) % 12}:{now.minute:02d}:{now.second:02d} "
        f"{'A' if now.hour < 12 else 'P'}M"
    )


def weekday_appended_str(string):
    weekdays = ["月", "火", "水", "木", "金", "土", "日"]

    def insert_weekday(
        m,
    ):  # マッチするたびに呼び出され、日付に曜日を付加した文字列を返す関数
        if m.end() < len(m.string) and re.match(" *[（(]", m.string[m.end():]):
            print(m.string[m.end():])
            return m[0]  # 変更せずにそのまま返す
        try:
            if m["year"]:
                y = int(m["year"])
            else:
                y = datetime.now().year
            return f"{m['date']}({weekdays[datetime(y, int(m['month']), int(m['day'])).weekday()]})"
        except ValueError:
            # 存在しない日付（例: 2026/02/30 など）の場合は置換せずそのまま返す
            return m[0]

    return re.sub(
        "(?P<date>(?:(?P<year>[0-9０-９]+)[/年])?(?P<month>[0-9０-９]+)[/月](?P<day>[0-9０-９]+)日?)",
        insert_weekday,
        string,
    )


def resub_outside(pat_repl, string, inside_pattern=r'"(\\.|[^"])*"'):
    # pat_repl = (pattern, replacement) or (pattern, replacement),)
    # r'"(\\.|[^"])*"' -> string enclosed in double quotes
    if not isinstance(pat_repl[0], (list, tuple)):
        pat_repl = (pat_repl,)
    pat_inside = re.compile(inside_pattern)
    s = ""
    while len(string) > 0:
        m = pat_inside.search(string)
        if m is not None:
            t = string[: m.start()]
            for p, r in pat_repl:
                t = re.sub(p, r, t)
            s += t + m[0]
            string = string[m.end() :]
        else:
            t = string
            for p, r in pat_repl:
                t = re.sub(p, r, t)
            s += t
            break
    return s


openfoam_src = (
    "https://develop.openfoam.com/Development/openfoam/tree/maintenance-v2106/src/"
)


def openfoam_bc_template_string(bc, indent="", include_src_url=False):
    s = indent + "{\n" + indent + "\ttype " + bc[0] + ";\n"
    if bc[1] != "":
        s += indent + "\t// " + bc[1].replace("\n", "\n" + indent + "\t// ") + "\n"
    if bc[2] != "":
        s += indent + "\t" + bc[2].replace("\n", "\n" + indent + "\t") + "\n"
    if include_src_url and bc[3] != "":
        s += indent + "\t// " + bc[3] + "\n"
    s += indent + "}\n"
    return s


class Maxima(object):
    def __init__(self):
        self.init()

    def init(self):
        if sys.platform == "win32":
            import pexpect.popen_spawn as psp  # pip install pexpect

            self.maxima = psp.PopenSpawn(maxima_location + " -q")
        else:
            import pexpect  # pip install pexpect

            self.maxima = pexpect.spawn(maxima_location, ["-q"])
        self.maxima.expect(".+")
        self.in_help = False
        self.commands_list = []
        for c in ("display2d: false$", "kill(labels)$"):
            self.maxima.sendline(c)
            while True:
                self.maxima.expect(".+")
                if sys.version_info.major > 2:
                    self.maxima.after = self.maxima.after.decode("UTF-8")
                if re.search(r"\(%i\d\)", self.maxima.after):
                    break
        self.last_input = "/* (%i1): */"

    def reset(self):
        for c in ("reset()$", "display2d: false$"):
            self.maxima.sendline(c)
            while True:
                self.maxima.expect(".+")
                if sys.version_info.major > 2:
                    self.maxima.after = self.maxima.after.decode("UTF-8")
                if re.search(r"\(%i\d\)", self.maxima.after):
                    break

    def expect(self, pattern, timeout=-1):
        # if timeout = -1, default value (30 s) is used.
        # if timeout = None, timeout never occures.
        try:
            self.maxima.expect(pattern, timeout)
            if sys.version_info.major > 2:
                # bytes -> str
                self.maxima.before = self.maxima.before.decode("UTF-8")
                self.maxima.after = self.maxima.after.decode("UTF-8")
            # maximaの改行コードは\r\nらしい
            self.maxima.before = self.maxima.before.replace("\r", "")
            self.maxima.after = self.maxima.after.replace("\r", "")
            if sys.platform.startswith("linux") and self.maxima.before.endswith(
                self.maxima.after
            ):
                self.maxima.before = self.maxima.before[: -len(self.maxima.after)]
        except:
            #            print(sys.exc_info())
            with wx.MessageDialog(
                None,
                _("{}\nMaximaを再起動します．").format(sys.exc_info()[0]),
                _("例外発生"),
                style=wx.ICON_ERROR,
            ) as md:
                md.ShowModal()
            if sys.platform == "win32":
                self.maxima.kill(0)
            else:
                self.maxima.close()
            self.init()
            raise

    def send_commands(self, commands, replace=False):
        debug = False
        if debug:
            print("send_commands")
        if len(self.commands_list) > 0:
            commands_list_remain = self.commands_list
            self.commands_list = []
        else:
            commands_list_remain = None
        commands = re.sub(r"/\*(\*(?!/)|[^*])*\*/", "", commands)  # remove comment
        while True:
            m = re.search(":lisp |[;$]", commands)
            if m:
                if m[0] == ":lisp ":
                    m = commands.find(";")
                    if m != -1:
                        self.commands_list.append(commands[: m + 1].strip())
                        commands = commands[m + 1 :]
                    else:
                        self.commands_list.append(commands.strip() + ";")
                        break
                else:
                    c = commands[: m.end()].strip()
                    if c not in ";$":
                        self.commands_list.append(c)
                    commands = commands[m.end() :]
            else:
                c = commands.strip()
                if c != "":
                    if c[-1] not in ";$":
                        c += ";"
                    self.commands_list.append(c)
                break
        if commands_list_remain is not None:
            self.commands_list.extend(commands_list_remain)
        if debug:
            print(f"    commands_list = {self.commands_list}")
        outputs = []
        while len(self.commands_list) > 0:
            c = self.commands_list.pop(0)
            self.maxima.sendline(c)
            if debug:
                print("    ----------")
                print(f'    command = "{c}"')
            try:
                self.expect(
                    r"(\(%i\d+\)|Enter space-separated numbers, `all' or `none':|.+\?)\s*$"
                )
            except:
                raise
            if self.maxima.before.startswith(c + "\n"):
                self.maxima.before = self.maxima.before[len(c) + 1 :]
            if debug:
                print(f'    before = "{self.maxima.before}"')
                print(f'    after = "{self.maxima.after}"')
            if self.maxima.after.startswith("(%i"):
                self.last_input = self.maxima.after
                s = self.maxima.before.lstrip("\n").rstrip()
                while c.endswith(";") and s == "":
                    self.expect(r"\(%i\d+\)")
                    if self.maxima.before.startswith(c + "\n"):
                        self.maxima.before = self.maxima.before[len(c) + 1 :]
                    s = self.maxima.before.lstrip("\n").rstrip()
                if debug:
                    print(f'    s = "{s}"')
                if c.endswith("$") and (
                    s == "" or s.startswith("(%i") or s.endswith("$")
                ):
                    if (
                        "incorrect syntax: " in s
                        or s.endswith(
                            " -- an error. To debug this try: debugmode(true);"
                        )
                        or "Maxima encountered a Lisp error: " in s
                    ):
                        l_output = len(s)
                        s = "/* ERROR: */\n" + s
                        if replace:
                            s = c + "\n" + s
                    else:
                        l_output = 0
                    continue
                i = len(s) - 5
                m = None
                while i >= 0:  # search (%o<number>) from tail
                    m = re.match(r"(\(%o\d+\))(.*)", s[i:], re.DOTALL)
                    if m:
                        break
                    else:
                        i -= 1
                if re.match(
                    r"(for|thru|while|unless) |(s?print|printf|display) *\(", c
                ):
                    if m:  # re.match(r'(\(%o\d+\))(.*)', s[i:])
                        s = self.modify_output(s[:i], remove_new_lines=False)
                        if not replace:
                            s += "\n\n/* " + m[1] + ": */\n" + self.modify_output(m[2])
                    else:
                        s = self.modify_output(s, remove_new_lines=False)
                    l_output = len(s)
                elif m:  # re.match(r'(\(%o\d+\))(.*)', s[i:])
                    if c.startswith("? ") or self.in_help:
                        l_output = 0
                        s = "/* HELP: */\n" + s[:i].rstrip()
                        if self.in_help:
                            self.in_help = False
                    elif c.startswith("example("):
                        l_output = 0
                        s = "/* EXAMPLE: */\n" + s[:i].rstrip()
                    else:
                        s = self.modify_output(m[2])
                        l_output = len(s)
                        if not replace:
                            s = "/* " + m[1] + ": */\n" + s
                elif c.startswith(":lisp "):
                    if not replace:
                        l_output = len(s)
                        s = "/* lisp: */\n" + s
                elif s.startswith("Warning: "):
                    i = s.find("\n\n")
                    if i != -1:
                        s = s[:i]
                    l_output = len(s)
                    s = "/* WARNING */\n" + s
                elif (
                    "incorrect syntax: " in s
                    or s.endswith(" -- an error. To debug this try: debugmode(true);")
                    or "Maxima encountered a Lisp error: " in s
                ):
                    l_output = len(s)
                    s = "/* ERROR: */\n" + s
                    if replace:
                        s = c + "\n" + s
                else:
                    print(f"\n----- UNCLEAR OUTPUT -----\n{s}\n")
                    l_output = 0
                    continue
                if debug:
                    print(f'    outputs = "{s}"')
                    print("    ----------")
                outputs.append(s)
            elif self.maxima.after.startswith(
                "Enter space-separated numbers, `all' or `none':"
            ):
                # example: ?? plot
                outputs.append(
                    self.maxima.before.lstrip("\n")
                    + self.maxima.after.rstrip()
                    + "\n\n"
                )
                self.in_help = True
                return outputs, 0
            else:
                # example: sum(x^i, i, 0, inf), simpsum;
                #          integrate(sin(2*%pi/lambda*(x - c*t)), t, 0, lambda/(2*%pi*c));
                i = re.search(r"[$;]", self.maxima.after)
                if i is not None:
                    self.maxima.after = self.maxima.after[i.end() :]
                outputs.append(self.maxima.after.strip() + "\n\n")
                return outputs, 0
        self.last_input = "/* " + self.last_input.strip() + ": */"
        return outputs, l_output  # l_output is used for selection range in a display

    @staticmethod
    def remove_redundant_parentheses(s):
        debug = False
        if debug:
            print("remove_redundant_parentheses")
            print(f'    initial string = "{s}"')
        if len(s) == 0:
            return "", 0, ""
        priority = {
            "=": 1000,  # equation start point
            "!!": 100,
            "!": 90,  # a!!! = (a!!)!
            "^^": 80,  # a^^b! = a^^(b!)
            "^": 80,  # a^b! = a^(b!)
            "**": 80,  # a**b! = a**(b!)
            ".": 70,  # a.b^c = a.(b^c)
            "/": 60,  # a/b.c = a/(b.c)
            "*": 59,  # a*b.c = a*(b.c), conversion (a*b)/c = a*b/c is done by adding another condition
            "+": 50,  # a + b*c = a + (b*c)
            "-": 50,  # a + b*c = a + (b*c)
        }
        if s[0] == "-":
            min_priority = last_priority = priority["*"]
            r = "-"
            s = s[1:]
        else:
            min_priority = last_priority = priority["="]
            r = ""
        pat = re.compile(
            r'(?P<string>"(?:[^"\\]|\\.)*")'
            "|"
            r"(?P<operator>!!?|\^\^?|\*\*?|\.(?![0-9])|[/+\-=])"
            "|"  # 書き換えたらpat_operatorも書き換える
            r"(?:(?P<function>[a-zA-Z_][a-zA-Z_0-9\[\]]*)\()"
            "|"  # parenthesis_startよりも前！
            r"(?P<parenthesis_start>\()"
            "|"  # functionよりも後！
            r"(?P<parenthesis_end>\))"
            "|"
            r"(?P<bracket_start>\[)"
            "|"
            r"(?P<bracket_end>\])"
        )
        pat_operator = re.compile(
            r"!!?|\^\^?|\*\*?|\.(?![0-9])|[/+\-=]"
        )  # 書き換えたらpat_operatorの?P<operator>も書き換える
        while len(s) > 0:
            if debug:
                print(f'    while, s = "{s}"')
            m = pat.search(s)
            if not m:
                r += s
                if debug:
                    print(f'    no operator/function/(, r = "{r}"')
                break
            if m.lastgroup == "string":
                r += s[: m.end()]
                s = s[m.end() :]
                if debug:
                    print(f'    skip string, r = "{r}"')
            elif m.lastgroup == "operator":
                last_priority = priority[m.group()]
                if (
                    r.endswith("^") and s[0] == "-"
                ):  # not update min_priority in the case of a^-b
                    pass
                elif min_priority > last_priority:
                    min_priority = last_priority
                r += s[: m.end()]
                s = s[m.end() :]
                if debug:
                    print(f"    operator {m.group()}, min_priority = {min_priority}")
            elif m.group("function") is not None:
                if debug:
                    print(f'    function = "{m.group("function")}", ')
                r += s[: m.end()]
                inside, _, s = Maxima.remove_redundant_parentheses(s[m.end() :])
                if (
                    m.group() == "diff"
                    and inside.endswith(",1")
                    and inside[:-2].count(",") == 1
                ):
                    r += inside[:-2] + ")"
                else:
                    r += inside + ")"
                if debug:
                    print(f'    function, r = "{r}", ')
            elif m.lastgroup == "parenthesis_start":
                r += s[: m.end() - 1]  # string before '('
                if debug:
                    print("    (")
                    print(f'        r = "{r}"')
                inside, inside_priority, s = Maxima.remove_redundant_parentheses(
                    s[m.end() :]
                )
                if debug:
                    print(
                        f'        inside = "{inside}", inside_priority = {inside_priority}, s = "{s}"'
                    )
                m = pat_operator.match(s)
                if m:
                    if debug:
                        print(f'        following operator = "{m.group()}"')
                    if not r.endswith("%e^-") and (
                        (
                            last_priority == priority["="]
                            or last_priority <= inside_priority
                        )
                        and (
                            inside_priority >= priority[m.group()]
                            or inside_priority == priority["*"]
                            and m.group() == "/"
                        )
                    ):  # conversion (a*b)/c = a*b/c is done here
                        if r.endswith("+") and inside.startswith("-"):  # +- -> -
                            r = r[:-1]
                        r += inside + s[: m.end()]
                    else:  # append parentheses in the case of %e^-(a*b)
                        r += "(" + inside + ")" + s[: m.end()]
                    last_priority = priority[m.group()]
                    if min_priority > last_priority:
                        min_priority = last_priority
                    s = s[m.end() :]
                else:  # no operator follows after a closing parenthesis
                    if debug:
                        print(f"        no following operator, r = {r}")
                    if not r.endswith("%e^-") and last_priority <= inside_priority:
                        r += inside
                    else:  # append parentheses in the case of %e^-(a*b)
                        r += "(" + inside + ")"
                if debug:
                    print(f'        r = "{r}", min_priority = "{min_priority}"')
            elif m.lastgroup == "parenthesis_end":
                r += s[: m.end() - 1]  # string before ')'
                if debug:
                    print(f'    ), r = "{r}", remainder = "{s[m.end() :]}"')
                return r, min_priority, s[m.end() :]
            elif m.lastgroup == "bracket_start":
                r += s[: m.end()]  # string until '['
                if debug:
                    print("    [")
                    print(f'        r = "{r}"')
                inside, _, s = Maxima.remove_redundant_parentheses(s[m.end() :])
                r += inside  # including ']'
                if debug:
                    print(f'        r = "{r}"')
            elif m.lastgroup == "bracket_end":
                r += s[: m.end()]  # string until ']'
                if debug:
                    print(f'    ], r = "{r}", remainder = "{s[m.end() :]}"')
                return r, min_priority, s[m.end() :]
        if debug:
            print(f'    return, r = "{r}", min_priority = {min_priority}')
        return r, min_priority, ""

    def modify_output(self, s, remove_new_lines=True):
        debug = False
        if debug:
            print(f'modify_output 0 = "{s}"')
        if remove_new_lines:
            # r'"(\\.|[^"])*"' -> string enclosed in double quotes
            s = resub_outside((r" *\n *", ""), s, r'"(\\.|[^"])*"').strip()
        s = resub_outside(
            (
                (" ", ""),  # remove spaces
                (r"'?([_A-Za-z][_A-Za-z0-9]*)\(", r"\1("),
            ),  # 'func( -> func(
            s,
            r'"(\\.|[^"])*"',
        )
        if debug:
            print(f'modify_output 1 = "{s}"')
        s = self.remove_redundant_parentheses(s)[0]
        if debug:
            print(f'modify_output 2 = "{s}"')
        s = resub_outside(
            (
                (r"([^(^\[=,])-", r"\1 - "),
                (r"([+=])", r" \1 "),
                (",", ", "),
                (r"([^_A-Za-z](?:[0-9]+\.?|\.[0-9]+)[eb]) ([-+]) ([0-9])", r"\1\2\3"),
            ),  # 1.0e + 10 -> 1.0e+10
            s,
            r'"(\\.|[^"])*"',
        )
        if debug:
            print(f'modify_output 3 = "{s}"')
        return s

    def __del__(self):
        try:
            self.maxima.sendline("quit();")
        except:
            pass
        if sys.platform == "win32":
            self.maxima.kill(0)
        else:
            self.maxima.close()


class MyTextCtrl(wx.TextCtrl):
    colors = (
        (0, 0, 0),  # black
        (255, 0, 0),  # red
        (0, 0, 255),  # blue
        (255, 165, 0),  # orange
        (0, 128, 0),  # green
        (128, 0, 0),  # maroon
        (192, 192, 192),  # silver
        (255, 0, 255),  # fuchsia magenta
    )
    str_menu_wo_shortcut = _("通常入力モード")
    str_menu_with_shortcut = _("コマンドショートカットモード")
    str_wo_shortcut = _(
        "Shift+EnterでMaximaコマンドを評価します．上下を空行で挟まれた部分，または選択部分をMaximaコマンドとして解釈します．\n"
        + "EscキーでMaximaコマンドのショートカットが使えるようになります．"
    )
    str_with_shortcut = _(
        "p[A]rtfrac: 部分分数分解 | [D]iff: 微分 | [E]xpand: 展開 | [F]actor: 因数分解 | [H]line: 区切り線 | "
        + "[I]ntegrate: 積分 | f[L]oat: 数値化 | [M]ultthru: 先頭を各項にかけて展開 | s[O]lve: 方程式を解く | "
        + "[P]arenthesis: 丸括弧でくくる | ise[Q]ual: 両辺が等しいか | [R]at: 項でまとめる | [S]implify: 簡単化 | "
        + "s[U]bst: 後で代入 | e[V]: 先に代入\n"
        + "Escキーで通常入力に戻ります．"
    )
    completion_expressions = (
        "%e",
        "%gamma",
        "%i",
        "%pi",
        ":lisp $%;",
        "abs(x)",
        "acos(x)",
        "acosh(x)",
        "asin(x)",
        "asinh(x)",
        "assume(x > 0, ...)$ /* <-> forget(x > 0, ...)$ */ facts();",
        "atan(x)",
        "atanh(x)",
        "atan2(y, x)",
        "atvalue(f(x), x = x0, f0)",
        "bc2(ode2('diff(y, x) ..., y, x), x = x1, y = y1, x = x2, y = y2)",
        "binomial(n, k)",
        "ceiling(x)",
        "cos(x)",
        "cosh(x)",
        "determinant(matrix)",
        "depends(f_1, x_1, ..., [f_n, g_n], [x_n, y_n])",
        "dependencies",
        'diag([a11, a22, ...]) /* needs load("diag") */',
        "diff(expr, x)",
        "diff(expr, x, n)",
        "display(expr_1, ..., expr_n)",
        "eigenvalues(matrix)",
        "eigenvectors(matrix)",
        "erf(x)",
        "erfc(x)",
        "ev(expr, x = a)",
        "exp(x)",
        "example(topic)",
        "expand(expr)",
        "declare(a_1, integer, ...)$ /* <-> remove(a_1, integer, ...)$ */ facts();",
        "desolve('diff(f(x), x) ..., f(x))",
        "desolve(['diff(f(x), x) ..., 'diff(g(x), x) ...], [f(x), g(x)])",
        "factor(expr)",
        "factorial(n)",
        "facts()",
        "float(expr)",
        "floor(x)",
        "forget(x > 0, ...)$",
        "for variable: initial_value step increment thru limit do (body, ...)",
        "for variable: initial_value step increment while condition do (body, ...)",
        "for variable: initial_value step increment unless condition do (body, ...)",
        "for variable in [list] do (body, ...)",
        "for variable in [list] do (body, ...)",
        "fullratsimp(expr)",
        "fpprec: digits$",
        "ic1(ode2('diff(y, x) ..., y, x), x = x0, y = y0)",
        "ic2(ode2('diff(y, x) ..., y, x), x = x0, y = y0, 'diff(y, x) = dy0)",
        "ident(n)",
        "if cond_1 then expr_1",
        "if cond_1 then expr_1 else expr_0",
        "if cond_1 then expr_1 elseif cond_2 then expr_2 elseif ... else expr_0",
        "inf /* real positive infinity */",
        "infinity /* complex infinity */",
        "integrate(expr, x)",
        "integrate(expr, x, a, b)",
        "invert(matrix)",
        "kill(a_1, ...)$",
        "kill(all)$",
        "kron_delta(x1, x2, ...)",
        'levi_civita([i, j, k]) /* needs load("itensor") */',
        "limit(expr, x, val)",
        "matrix([a_11, ...], [a_21, ...])",
        "makelist(expr, i, i_0, i_1)",
        "max(x_1, ...)",
        "minf /* real negative infinity */",
        "min(x_1, ...)",
        "mod(x, y)",
        "multthru(expr)",
        "multthru(x, expr)",
        "newline()",
        "ode2('diff(y, x) ..., y, x)",
        "ode2('diff(y, x) ..., y, x); bc2(%, x = x1, y = y1, x = x2, y = y2)",
        "ode2('diff(y, x) ..., y, x); ic1(%, x = x0, y = y0)",
        "ode2('diff(y, x) ..., y, x); ic2(%, x = x0, y = y0, 'diff(y, x) = dy0)",
        "partfrac(expr, x)",
        'plot2d(f(x), [x, x_min, x_max], [style, lines], [color, red], [legend, "f(x)"], [xlabel, "x"], '
        + '[ylabel, "y"], [y, y_min, y_max])$',
        'plot2d([f(x), g(x)], [x, x_min, x_max], [style, lines], [color, red], [legend, "f(x)", "g(x)"], '
        + '[xlabel, "x"], [ylabel, "y"], [y, y_min, y_max])$',
        "plot2d(discrete, [x_0, ...], [y_0, ...], [x, x_min, x_max], [style, points], [color, red], "
        + '[legend, "series 1"], [xlabel, "x"], [ylabel, "y"], [y, y_min, y_max])$',
        "plot2d(discrete, [x_0, y_0], [x_1, y_1], [x, x_min, x_max], [style, points], [color, red], "
        + '[legend, "series 1"], [xlabel, "x"], [ylabel, "y"], [y, y_min, y_max])$',
        "print(expr_1, ..., expr_n)",
        'printf(true, "string", expr_1, ..., expr_n) /* format example: ~d~t~3,1e~t~g~% */',
        "product(expr, i, i_0, i_1)",
        "product(expr, i, i_0, i_1), simpproduct",
        "radcan(expr)",
        "rat(expr, x_1, ...)",
        "rationalize(expr)",
        "ratsimp(expr)",
        "remove(a_1, integer, ...)$",
        "round(x)",
        "simpproduct",
        "simpsum",
        "sin(x)",
        "sinh(x)",
        "solve(expr, x)",
        "solve([eqn_1, ...], [x_1, ...])",
        "sprint(expr_1, ..., expr_n) /* in one line */",
        "sqrt(x)",
        "subst(a, x, expr)",
        "sum(expr, i, i_0, i_1)",
        "sum(expr, i, i_0, i_1), simpsum",
        "tan(x)",
        "tanh(x)",
        "taylor(expr, x, a, n)",
        "thru count do (body, ...)",
        "trigexpand(expr)",
        "trigsimp(expr)",
        "transpose(matrix)",
        "unless  unless condition do (body, ...)",
        "while condition do (body, ...)",
    )

    def __init__(
        self,
        parent,
        id=wx.ID_ANY,
        value=wx.EmptyString,
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=0,
        font=None,
    ):
        if sys.platform == "win32" and value == wx.EmptyString:
            # Font is never reflected as long as value is empty
            super(MyTextCtrl, self).__init__(parent, id, f" {value}", pos, size, style)
            self.SetSelection(0, 1)
        else:
            super(MyTextCtrl, self).__init__(parent, id, value, pos, size, style)
        self.font = font
        self.escape_from_shortcut_function = None
        if self.font is not None:
            self.SetFont(self.font)
            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))
        self.maxima = Maxima()
        self.shortcut = False
        self.last_value = self.GetValue()  # unicode
        self.operations = [[0, "", self.last_value]]
        self.operation_index = len(self.operations)
        self.record_op = True
        self.completion_from = None
        self.completion_candidates = []
        self.completion_index = 0
        self.Bind(
            wx.EVT_TEXT, self.OnText
        )  # テキストボックスの内容が書き換わった後に発生
        self.Bind(
            wx.EVT_CHAR_HOOK, self.OnCharHook
        )  # キーが押された瞬間，コントロールに届く前に発生
        self.Bind(wx.EVT_TEXT_PASTE, self.OnPaste)  # テキストが貼り付けられる直前
        if sys.platform == "darwin":
            try:
                self.OSXDisableAllSmartSubstitutions()
            except:
                pass
        self.debug = False

    def shorten(self, s):
        return s if len(s) <= 23 else f"{s[:10]}...{s[-10:]}"

    def record_operation(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        v = self.GetValue()  # unicode
        d = str_diff(self.last_value, v)
        if d[1] == "" and d[2] == "":
            self.operation_index = len(self.operations)
            return
        if self.debug:
            print(
                f"{sys._getframe().f_code.co_name}: "
                f'"{self.shorten(self.last_value)}" -> "{self.shorten(v)}"'
            )
            print(
                f"{sys._getframe().f_code.co_name}: "
                f"d = {[d[0], self.shorten(d[1]), self.shorten(d[2])]}"
            )
        l = self.operations[-1]
        if (
            self.operation_index == len(self.operations)
            and l[1] == ""
            and d[1] == ""
            and len(d[2]) == 1
            and l[0] + len(l[2]) == d[0]
        ):
            #                                l[0]    l[0] + len(l[2])
            #                                 |             |
            # l: [i_l, '', 'aaaaaaaaaaaaaa']  aaaaaaaaaaaaaa|
            # d: [i_d, '', 'a'             ]                a
            #                                               |
            #                                              d[0]
            l[2] += d[2]
        elif (
            self.operation_index == len(self.operations)
            and l[2] == ""
            and d[2] == ""
            and len(d[1]) == 1
            and d[0] + len(d[1]) == l[0]
        ):
            #                                 l[0]
            #                                  |
            # l: [i_l, 'aaaaaaaaaaaaaa', '']   aaaaaaaaaaaaaa
            # d: [i_d, 'a',              '']  a|
            #                                 ||
            #                                /  \
            #                             d[0]  d[0] + len(d[1])
            l[0] = d[0]
            l[1] = d[1] + l[1]
        else:
            self.operations.append(d)
            if len(self.operations) > 100:
                del self.operations[: len(self.operations) - 100]
            self.operation_index = len(self.operations)
        if self.debug:
            print(
                f"{sys._getframe().f_code.co_name}: "
                f"operations = {[[i[0], self.shorten(i[1]), self.shorten(i[2])] for i in self.operations]}"
            )
        self.last_value = v  # unicode

    def WriteText(self, text, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        super(MyTextCtrl, self).WriteText(text)
        self.record_op = True

    def SetValue(self, value, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        super(MyTextCtrl, self).SetValue(value)
        self.record_op = True

    def Replace(self, from_, to_, value, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        super(MyTextCtrl, self).Replace(from_, to_, value)
        self.record_op = True

    def Remove(self, from_, to_, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        super(MyTextCtrl, self).Remove(from_, to_)
        self.record_op = True

    def Cut(self, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        super(MyTextCtrl, self).Cut()
        pyperclip.copy(pyperclip.paste())
        self.record_op = True

    def Copy(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        super(MyTextCtrl, self).Copy()
        pyperclip.copy(pyperclip.paste())

    def Paste(self, record_op=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.record_op = record_op
        pyperclip.copy(pyperclip.paste())
        super(MyTextCtrl, self).Paste()
        self.record_op = True

    def OnText(self, event):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if self.record_op:
            self.record_operation()
        # Geminiが不要と言ったので外した        if self.font is not None:
        # Geminiが不要と言ったので外した            self.SetFont(self.font)
        # Geminiが不要と言ったので外した            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))
        # Geminiが不要と言ったので外した        self.SetModified(True)
        # ※ 描画崩れがどうしても頻発する場合のみ残す（基本はフォント設定を外せば自然に直ることも多いです）
        wx.CallAfter(self.Refresh)

    #        event.Skip()  # イベントを親や他のハンドラに伝播させるために書くと安全です

    def insert_shortcut(
        self,
        prefix,
        postfix,
        selection_wo_original,
        find=None,
        replace=None,
        record_op=True,
    ):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        v = self.GetStringSelection()
        if find is not None:
            v = re.sub(find, replace, v)
        self.Replace(s[0], s[1], prefix + v + postfix, record_op)
        self.SetSelection(
            s[0]
            + (
                selection_wo_original[0]
                if selection_wo_original[0] <= len(prefix)
                else len(v) + selection_wo_original[0] - 1
            ),
            s[0]
            + (
                selection_wo_original[1]
                if selection_wo_original[1] <= len(prefix)
                else len(v) + selection_wo_original[1] - 1
            ),
        )

    def OnCharHook(self, event):
        #        print(event.GetKeyCode())
        if sys.platform.startswith("linux"):
            if event.GetModifiers() == wx.MOD_SHIFT:
                if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
                    self.send_commands_to_maxima()
                    return
                elif event.GetKeyCode() == wx.WXK_SPACE:
                    self.completion()
                    return
            elif event.GetModifiers() == wx.MOD_CONTROL:
                if event.GetKeyCode() == wx.WXK_RIGHT:
                    self.indent("    ")
                    return
                elif event.GetKeyCode() == wx.WXK_LEFT:
                    self.unindent("    ")
                    return
                elif event.GetKeyCode() == wx.WXK_DOWN:
                    self.indent("\t")
                    return
                elif event.GetKeyCode() == wx.WXK_UP:
                    self.unindent("\t")
                    return
        if self.shortcut:
            if event.GetKeyCode() == ord("A"):
                #                      0123456789  0  12345
                self.insert_shortcut("(partfrac(", ", x))", (13, 14))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("D"):
                #                      012345  6  78901
                self.insert_shortcut("(diff(", ", x))", (9, 10))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("E"):
                #                      01234567  8  90
                self.insert_shortcut("(expand(", "))", (1, 10))
            elif event.GetKeyCode() == ord("F"):
                #                      01234567  8  90
                self.insert_shortcut("(factor(", "))", (1, 10))
            elif event.GetKeyCode() == ord("H"):
                self.WriteText(
                    "/* -------------------------------------------------- */\n"
                )
            elif event.GetKeyCode() == ord("I"):
                #                      01234567890  1  23456
                self.insert_shortcut("(integrate(", ", x))", (14, 15))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("L"):
                #                      0123456  7  89
                self.insert_shortcut("(float(", "))", (1, 9))
            elif event.GetKeyCode() == ord("M"):
                #                      0123456789  0  12
                self.insert_shortcut("(multthru(", "))", (1, 12))
            elif event.GetKeyCode() == ord("O"):
                #                      0123456  7  89012
                self.insert_shortcut("(solve(", ", x))", (10, 11))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("P"):
                #                      0  1  2
                self.insert_shortcut("(", ")", (1, 2))
            elif event.GetKeyCode() == ord("Q"):
                #                      0123456789  0  123
                self.insert_shortcut("(is(equal(", ")))", (1, 13), r"\s+=\s+", ", ")
            elif event.GetKeyCode() == ord("R"):
                #                      01234  5  67890
                self.insert_shortcut("(rat(", ", x))", (8, 9))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("S"):
                #                      01234567890123456789012345678  9  0123
                self.insert_shortcut("(trigsimp(fullratsimp(radcan(", "))))", (1, 33))
            elif event.GetKeyCode() == ord("U"):
                #                      0123456789012  3  45
                self.insert_shortcut("(subst(a, x, ", "))", (7, 11))
                self.escape_from_shortcut_function(event)
            elif event.GetKeyCode() == ord("V"):
                #                      0123  4  567890123
                self.insert_shortcut("(ev(", ", x = a))", (7, 12))
                self.escape_from_shortcut_function(event)
            else:
                event.Skip()
        else:
            self.record_op = True
            event.Skip()
            if (
                self.completion_from is not None
                and event.GetModifiers() != wx.MOD_SHIFT
            ):
                self.completion_from = None

    def OnPaste(self, event):
        # 貼り付け時はIMEが絡まないので、これまで通りプレーンテキスト化
        if wx.TheClipboard.Open():
            data = wx.TextDataObject()
            if wx.TheClipboard.GetData(data):
                self.WriteText(data.GetText())
            wx.TheClipboard.Close()
        if self.font is not None:
            self.SetFont(self.font)
            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))

    def Undo(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.completion_from = None
        if self.operation_index == 0:
            return
        elif self.operation_index == len(self.operations):
            self.record_operation()
        self.operation_index -= 1
        o = self.operations[self.operation_index]
        if self.debug:
            print(
                f'{sys._getframe().f_code.co_name}: "{self.shorten(o[2])}" -> "{self.shorten(o[1])}"'
            )
            if o[2] != self.GetRange(o[0], o[0] + len(o[2])):
                print(
                    f'{sys._getframe().f_code.co_name}: !!!!! "{o[2]}" != "{self.GetRange(o[0], o[0] + len(o[2]))}"'
                )
        self.Replace(o[0], o[0] + len(o[2]), o[1], record_op=False)

    def Redo(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.completion_from = None
        if self.operation_index == len(self.operations):
            return
        o = self.operations[self.operation_index]
        if self.debug:
            print(
                f'{sys._getframe().f_code.co_name}: "{self.shorten(o[1])}" -> "{self.shorten(o[2])}"'
            )
            if o[1] != self.GetRange(o[0], o[0] + len(o[1])):
                print(
                    f'{sys._getframe().f_code.co_name}: !!!!! "{o[1]}" != "{self.GetRange(o[0], o[0] + len(o[1]))}"'
                )
        self.Replace(o[0], o[0] + len(o[1]), o[2], record_op=False)
        self.operation_index += 1

    def LoadFile(self, filename, fileType=wx.TEXT_TYPE_ANY):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        with open(filename, "rb") as f:
            s = f.read()
        try:
            s = s.decode("UTF-8")  # unicode
            char_code = "UTF-8"
        except:
            s = s.decode("CP932")  # unicode
            char_code = "CP932"
        if s.find("\r\n") != -1:
            return_code = "CR+LF"
            s = s.replace("\r\n", "\n").replace("\r", "\n")
        elif s.find("\r") != -1:
            return_code = "CR"
            s = s.replace("\r", "\n")
        else:
            return_code = "LF"
        self.SetValue(s)
        return char_code, return_code

    def completion(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if self.completion_from is None:
            s = self.GetSelection()
            v = self.GetValue()  # unicode
            i = s[0] - 1
            while True:
                if i < 0:
                    self.completion_from = 0
                    break
                elif v[i] in r"/\%+-^_?:":
                    self.completion_from = i
                    break
                elif (
                    v[i]
                    not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
                ):
                    self.completion_from = i + 1
                    break
                i -= 1
            p = v[self.completion_from : s[1]]
            if len(p) == 0:
                self.completion_from = None
                return
            self.completion_candidates = [
                i
                for i in self.completion_expressions
                if i.lower().startswith(p.lower()) or i.upper().startswith(p.upper())
            ]
            if len(self.completion_candidates) == 0:
                self.completion_from = None
                return
            self.completion_index = 0
        self.completion_forward()

    def completion_forward(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if self.completion_from is not None:
            self.completion_index %= len(self.completion_candidates)
            self.Replace(
                self.completion_from,
                self.GetSelection()[1],
                self.completion_candidates[self.completion_index],
                record_op=False,
            )
            #            self.SetSelection(self.completion_from, self.GetInsertionPoint())
            self.completion_index += 1

    def completion_backward(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if self.completion_from is not None:
            self.completion_index = (self.completion_index - 2) % len(
                self.completion_candidates
            )
            self.Replace(
                self.completion_from,
                self.GetSelection()[1],
                self.completion_candidates[self.completion_index],
                record_op=False,
            )
            #            self.SetSelection(self.completion_from, self.GetInsertionPoint())
            self.completion_index += 1

    def send_commands_to_maxima(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] == s[1]:
            v = self.GetValue()  # unicode
            # a + b;\n
            # \n
            # b + c;\n
            # c + d;\n
            # \n
            # d + e;
            i = v.rfind("\n\n", 0, s[0])
            if i == -1:
                i = 0
            else:
                i += 2
            j = v.find("\n\n", s[0])
            if j == -1:
                j = len(v.rstrip())
            commands = v[i:j]
            m = re.match(r"(?:/\* \(%i\d+\): \*/\n)+", commands)
            if m:
                commands = commands[m.end() :]
                self.Remove(i, i + m.end(), record_op=False)
                j -= m.end()
            if commands == "":
                return
            elif commands[-1] not in ";$":
                self.SetInsertionPoint(j)
                self.WriteText(";")
                j += 1
            self.SetInsertionPoint(i)
            self.WriteText(self.maxima.last_input + "\n")
            self.SetInsertionPoint(j + len(self.maxima.last_input) + 1)
            try:
                outputs, l_output = self.maxima.send_commands(commands)
                if len(outputs) > 0:
                    self.WriteText("\n\n" + "\n\n".join(outputs))
                    j = self.GetInsertionPoint()
                    self.SetSelection(j - l_output, j)
            except:
                #                print(sys.exc_info())
                pass
        else:
            try:
                outputs, l_output = self.maxima.send_commands(
                    self.GetStringSelection(), replace=True
                )
                self.Replace(s[0], s[1], "\n".join(outputs))
                j = self.GetInsertionPoint()
                self.SetSelection(j - l_output, j)
            except:
                #                print(sys.exc_info())
                pass

    def set_negative(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            ss = self.GetStringSelection()
            try:
                v = "\n".join(
                    self.maxima.send_commands("-(" + ss + ")", replace=True)[0]
                )
                if ss[0] == "(" and ss[-1] == ")":
                    v = "(" + v + ")"
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))
            except:
                #                print(sys.exc_info())
                pass

    def set_reciprocal(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            try:
                v = "\n".join(
                    self.maxima.send_commands(
                        "1/(" + self.GetStringSelection() + ")", replace=True
                    )[0]
                )
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))
            except:
                #                print(sys.exc_info())
                pass

    def multiply(self, multiplier):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        if s[0] != s[1]:
            try:
                v = "\n".join(
                    self.maxima.send_commands(
                        "multthru("
                        + multiplier
                        + ","
                        + self.GetStringSelection()
                        + ")",
                        replace=True,
                    )[0]
                )
                w = self.GetStringSelection()
                if w[0] == "(" and w[-1] == ")":
                    s[0] += 1
                    s[1] -= 1
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))
            except:
                #                print(sys.exc_info())
                pass

    def plus(self, additive):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        if s[0] != s[1]:
            try:
                v = "\n".join(
                    self.maxima.send_commands(
                        additive + "+" + self.GetStringSelection(), replace=True
                    )[0]
                )
                w = self.GetStringSelection()
                if w[0] == "(" and w[-1] == ")":
                    s[0] += 1
                    s[1] -= 1
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))
            except:
                #                print(sys.exc_info())
                pass

    def power(self, exponent):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        if s[0] != s[1]:
            try:
                v = "\n".join(
                    self.maxima.send_commands(
                        "(" + self.GetStringSelection() + ")^(" + exponent + ")",
                        replace=True,
                    )[0]
                )
                w = self.GetStringSelection()
                if w[0] == "(" and w[-1] == ")":
                    s[0] += 1
                    s[1] -= 1
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))
            except:
                #                print(sys.exc_info())
                pass

    def exchange_hands(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = self.GetStringSelection()
            l = v.split("=")
            if len(l) > 1:
                v = " = ".join([i.strip() for i in reversed(l)])
                self.Replace(s[0], s[1], v)
                self.SetSelection(s[0], s[0] + len(v))

    def declare_integer(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = self.GetStringSelection()
            w = (
                "("
                + ", integer, ".join([i.strip() for i in v.split(",")])
                + ", integer)"
            )
            v = "declare" + w + "$ /* <-> remove" + w + "$ */ facts();"
            self.Replace(s[0], s[1], v)
            self.SetInsertionPoint(s[0] + len(v))

    def select_bracket(self, parentheses):
        r = str_range_between(self.GetValue(), self.GetSelection(), parentheses)
        if r is None:
            print("\a")  # beep
        else:
            self.SetSelection(*r)

    def colorize_texts(
        self, parentheses=None, literals=None, literal_escape="", line_comments=None
    ):
        for i in str_levels(
            self.GetValue(), parentheses, literals, literal_escape, line_comments
        ):
            j = i[2] % len(self.colors)
            self.SetStyle(
                i[0],
                i[1],
                wx.TextAttr(
                    wx.Colour(
                        self.colors[j][0], self.colors[j][1], self.colors[j][2], 255
                    )
                ),
            )

    def reset_styles(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.SetStyle(0, len(self.GetValue()), wx.TextAttr(wx.BLACK, wx.WHITE))
        if self.font is not None:
            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))

    def re_sub_in_top_level(
        self,
        pattern,
        repl,
        parentheses=None,
        literals=None,
        literal_escape="",
        line_comments=None,
    ):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetStringSelection()
        levels = str_levels(s, parentheses, literals, literal_escape, line_comments)
        if len(levels) == 0:
            return
        top = min([i[2] for i in levels])
        r = ""
        for i in levels:
            if i[2] == top:
                r += re.sub(pattern, repl, s[i[0] : i[1]])
            else:
                r += s[i[0] : i[1]]
        return r

    def indent(self, indenter=" "):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        v = self.GetValue()
        s[0] = v.rfind("\n", 0, s[0]) + 1
        s[1] = v.find("\n", max(s[1] - 1, s[0]))
        if s[1] == -1:
            s[1] = len(v)
        v = re.sub(r"(^|\n)", r"\1" + indenter, v[s[0] : s[1]])
        if self.font is not None:
            self.SetFont(self.font)
            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))
        self.Replace(s[0], s[1], v)
        self.SetSelection(s[0], s[0] + len(v))

    def unindent(self, indenter=None):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        v = self.GetValue()
        s[0] = v.rfind("\n", 0, s[0]) + 1
        s[1] = v.find("\n", s[1])
        if s[1] == -1:
            s[1] = len(v)
        if indenter is None:
            v = re.sub(r"(^|\n)[^\n]", r"\1", v[s[0] : s[1]])
        else:
            v = re.sub(r"(^|\n)" + indenter, r"\1", v[s[0] : s[1]])
        if self.font is not None:
            self.SetFont(self.font)
            self.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=self.font))
        self.Replace(s[0], s[1], v)
        self.SetSelection(s[0], s[0] + len(v))

    def change_leading_space_to_tab(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = w = self.GetStringSelection()
        else:
            v = w = self.GetValue()
        while True:
            w, n = re.subn(r"((?:^|\n)\s*)[ 　]{4}", r"\1\t", w)
            if n == 0:
                break
        if v != w:
            if s[0] != s[1]:
                self.Replace(s[0], s[1], w)
                self.SetSelection(s[0], s[0] + len(w))
            else:
                self.SetValue(w)

    def change_leading_tab_to_space(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = w = self.GetStringSelection()
        else:
            v = w = self.GetValue()
        while True:
            w, n = re.subn(r"((?:^|\n)\s*)\t", r"\1    ", w)
            if n == 0:
                break
        if v != w:
            if s[0] != s[1]:
                self.Replace(s[0], s[1], w)
                self.SetSelection(s[0], s[0] + len(w))
            else:
                self.SetValue(w)

    def delete_trailing_spaces(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = w = self.GetStringSelection()
        else:
            v = w = self.GetValue()
        w = re.sub(r"[ \t]+(\n|$)", r"\1", w)
        if v != w:
            if s[0] != s[1]:
                self.Replace(s[0], s[1], w)
                self.SetSelection(s[0], s[0] + len(w))
            else:
                self.SetValue(w)

    def transform_chars(self, method="upper"):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        if s[0] != s[1]:
            v = w = self.GetStringSelection()
        else:
            v = w = self.GetValue()
        if method == "upper":
            w = v.upper()
        elif method == "lower":
            w = v.lower()
        elif method == "capitalize":
            w = v.capitalize()
        elif method == "title":
            w = v.title()
        elif method == "swapcase":
            w = v.swapcase()
        elif method == "zenkaku":
            w = zenhan.h2z(v)
        elif method == "hankaku":
            w = zenhan.z2h(v)
        elif method == "hankaku_alnum":
            w = zenhan.z2h(v, mode=zenhan.ASCII | zenhan.DIGIT)
        if v != w:
            if s[0] != s[1]:
                self.Replace(s[0], s[1], w)
                self.SetSelection(s[0], s[0] + len(w))
            else:
                self.SetValue(w)

    def line_numbered(self, head=True, prefix="", suffix=": "):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = list(self.GetSelection())
        v = self.GetValue()
        s[0] = v.rfind("\n", 0, s[0]) + 1
        s[1] = v.find("\n", max(s[1] - 1, s[0]))
        if s[1] == -1:
            s[1] = len(v)
        v = line_numbered_str(v[s[0] : s[1]], head, prefix, suffix)
        self.Replace(s[0], s[1], v)
        self.SetSelection(s[0], s[0] + len(v))

    def insert_now(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        self.WriteText(now_string())

    def append_weekday(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        s = self.GetSelection()
        v = self.GetValue()
        if s[0] == s[1]:
            s = (0, len(v))
        v = weekday_appended_str(v[s[0] : s[1]])
        self.Replace(s[0], s[1], v)
        self.SetSelection(s[0], s[0] + len(v))

    def reset_maxima(self):
        self.maxima.reset()

    def __del__(self):
        try:
            del self.maxima
        except:
            pass


class MyFileDropTarget(wx.FileDropTarget):
    def __init__(self, window, parent):
        wx.FileDropTarget.__init__(self)
        self.window = window
        self.parent = parent

    def OnDropFiles(self, x, y, filenames):
        if os.path.isfile(filenames[-1]):
            self.window.SetFocus()
            self.window.SetPath(correct_file_name_in_unicode(filenames[-1]))
            self.parent.load_doc(filenames[-1])
            return True
        else:
            return False


class MyTable(wx.grid.GridTableBase):
    def __init__(self):
        wx.grid.GridTableBase.__init__(self)

    def GetNumberRows(self):
        return len(self.data)

    def GetNumberCols(self):
        return len(self.data[0])

    def GetRowLabelValue(self, row):
        try:
            return self.row_labels[row]
        except:
            return (
                str(row + 1).decode("UTF-8")
                if sys.version_info.major <= 2
                else str(row + 1)
            )

    def GetColLabelValue(self, col):
        return self.col_labels[col]

    def IsEmptyCell(self, row, col):
        try:
            return not self.data[row][col]
        except IndexError:
            return True

    def GetTypeName(self, row, col):
        return self.data_types[col]

    def AppendRows(self, numRows=1):
        self.data.extend([self.new_data[:] for i in range(numRows)])
        return True

    def InsertRows(self, pos=0, numRows=1):
        self.data[pos:pos] = [self.new_data[:] for i in range(numRows)]
        return True

    def DeleteRows(self, pos=0, numRows=1):
        if pos < 0 or pos >= self.GetNumberRows():
            return False
        del self.data[pos : pos + numRows]
        return True


class TableForFind(MyTable):
    def __init__(self, data=None):
        MyTable.__init__(self)
        self.row_label_size = 40
        self.col_label_size = 22
        self.COL_ACTIVE = 0
        self.COL_RE = 1
        self.COL_FIND = 2
        self.COL_REPLACE = 3
        self.col_labels = (
            _("検索対象"),
            _("正規表現"),
            _("検索文字列"),
            _("置換文字列"),
        )
        self.col_sizes = (60, 60, 220, 220)
        self.tooltips = (
            (
                _("検索対象にしたくない時にはチェックを外します"),
                _("Pythonのreモジュールの文法に従います"),
                None,
                None,
            ),
        )
        self.data_types = (
            wx.grid.GRID_VALUE_BOOL,
            wx.grid.GRID_VALUE_BOOL,
            wx.grid.GRID_VALUE_STRING,
            wx.grid.GRID_VALUE_STRING,
        )
        self.new_data = [True, False, None, None]
        if data is None:
            self.data = [
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
                self.new_data[:],
            ]
        elif sys.version_info.major <= 2:
            self.data = [
                [
                    i[self.COL_ACTIVE],
                    i[self.COL_RE],
                    i[self.COL_FIND].decode("UTF-8")
                    if type(i[self.COL_FIND]) is str
                    else i[self.COL_FIND],
                    i[self.COL_REPLACE].decode("UTF-8")
                    if type(i[self.COL_REPLACE]) is str
                    else i[self.COL_REPLACE],
                ]
                for i in data
            ]
        else:
            self.data = data

    def GetValue(self, row, col):
        if row < 0 or row >= len(self.data) or col < 0 or col >= len(self.data[row]):
            return ""
        if col in (self.COL_ACTIVE, self.COL_RE):
            return "1" if self.data[row][col] else ""
        else:
            return "" if self.data[row][col] is None else self.data[row][col]

    def SetValue(self, row, col, value):
        if col in (self.COL_ACTIVE, self.COL_RE):
            self.data[row][col] = bool(value)
        else:
            value = (
                value.decode("UTF-8")
                if sys.version_info.major <= 2 and type(value) is str
                else value
            )
            self.data[row][col] = None if value == "" else value

    def Clear(self):
        for i in range(self.GetNumberRows()):
            self.data[i] = self.new_data[:]

    def DataString(self):
        if len(self.data) == 0:
            return "None"
        s = "["
        for i in self.data:
            s += "[{}, {}, ".format(i[self.COL_ACTIVE], i[self.COL_RE])
            if i[self.COL_FIND] is not None:
                s += (
                    "'"
                    + i[self.COL_FIND]
                    .replace("\\", r"\\")
                    .replace("\r\n", r"\n")
                    .replace("\n", r"\n")
                    .replace("\r", r"\n")
                    .replace("'", r"\'")
                    + "', "
                )
            else:
                s += "None, "
            if i[self.COL_REPLACE] is not None:
                s += (
                    "'"
                    + i[self.COL_REPLACE]
                    .replace("\\", r"\\")
                    .replace("\r\n", r"\n")
                    .replace("\n", r"\n")
                    .replace("\r", r"\n")
                    .replace("'", r"\'")
                    + "'], "
                )
            else:
                s += "None], "
        return s[:-2] + "]"


class GridWithCellToolTip(wx.grid.Grid):
    def __init__(
        self,
        parent,
        id=wx.ID_ANY,
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=wx.WANTS_CHARS,
        name="",
        table=None,
    ):
        wx.grid.Grid.__init__(self, parent, id, pos, size, style, name)
        self.table = table
        if self.table is not None:
            self.SetTable(self.table, takeOwnership=True)
            try:
                self.SetRowLabelSize(self.table.row_label_size)
            except:
                pass
            try:
                self.SetColLabelSize(self.table.col_label_size)
            except:
                pass
            try:
                for i, j in enumerate(self.table.col_sizes):
                    self.SetColSize(i, j)
            except:
                pass
        self.EnableDragRowSize(
            False
        )  # needed to avoid "Segmentation fault: 11" in button_delete_gridOnButtonClick
        self.GetGridWindow().Bind(wx.EVT_MOTION, self.OnMouseOver)
        self.debug = False

    def OnMouseOver(self, event):
        # Method to calculate where the mouse is pointing and then set the tooltip dynamically.
        # https://stackoverflow.com/questions/20589686/tooltip-message-when-hovering-on-cell-with-mouse-in-wx-grid-wxpython
        if self.table.tooltips is not None:
            # Use CalcUnscrolledPosition() to get the mouse position within the entire grid including what's offscreen
            c = self.XYToCell(*self.CalcUnscrolledPosition(event.GetX(), event.GetY()))
            if c.Row != -1 and c.Col != -1:
                row = min(c.Row, len(self.table.tooltips) - 1)
                col = min(c.Col, len(self.table.tooltips[0]) - 1)
                s = self.table.tooltips[row][col]
                if s is None:
                    s = ""
                event.GetEventObject().SetToolTip(s)
        event.Skip()

    def AppendRows(self, numRows=1, updateLabels=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if wx.grid.Grid.AppendRows(self, numRows, updateLabels):
            self.UpdateView(wx.grid.GRIDTABLE_NOTIFY_ROWS_APPENDED, numRows)
            return True
        else:
            return False

    def InsertRows(self, pos=0, numRows=1, updateLabels=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        if wx.grid.Grid.InsertRows(self, pos, numRows, updateLabels):
            self.UpdateView(wx.grid.GRIDTABLE_NOTIFY_ROWS_INSERTED, pos, numRows)
            return True
        else:
            return False

    def DeleteRows(self, pos=0, numRows=1, updateLabels=True):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        total_rows = self.GetNumberRows()
        if total_rows == 0 or pos < 0 or pos >= total_rows:
            return False
        if pos + numRows > total_rows:
            numRows = total_rows - pos
        if wx.grid.Grid.DeleteRows(self, pos, numRows, updateLabels):
            self.UpdateView(wx.grid.GRIDTABLE_NOTIFY_ROWS_DELETED, pos, numRows)
            return True
        else:
            return False

    def UpdateView(self, messageId=None, comInt1=-1, comInt2=-1):
        # messageId = wx.grid.GRIDTABLE_NOTIFY_ROWS_APPENDED -> comInt1 = numRows
        # messageId = wx.grid.GRIDTABLE_NOTIFY_ROWS_INSERTED -> comInt1 = pos, comInt2 = numRows
        # messageId = wx.grid.GRIDTABLE_NOTIFY_ROWS_DELETED -> comInt1 = pos, comInt2 = numRows
        self.BeginBatch()
        if messageId is not None:
            self.ProcessTableMessage(
                wx.grid.GridTableMessage(self.table, messageId, comInt1, comInt2)
            )
        self.ProcessTableMessage(
            wx.grid.GridTableMessage(
                self.table, wx.grid.GRIDTABLE_REQUEST_VIEW_GET_VALUES
            )
        )
        self.EndBatch()
        self.AdjustScrollbars()
        self.ForceRefresh()

    def Copy(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        col = self.GetGridCursorCol()
        if self.table.data_types[col] == wx.grid.GRID_VALUE_STRING:
            pyperclip.copy(self.table.GetValue(self.GetGridCursorRow(), col))

    def Paste(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        col = self.GetGridCursorCol()
        if self.table.data_types[col] == wx.grid.GRID_VALUE_STRING:
            self.table.SetValue(self.GetGridCursorRow(), col, pyperclip.paste())
            self.ForceRefresh()

    def Cut(self):
        if self.debug:
            print(f"----- {sys._getframe().f_code.co_name} -----")
        col = self.GetGridCursorCol()
        if self.table.data_types[col] == wx.grid.GRID_VALUE_STRING:
            row = self.GetGridCursorRow()
            pyperclip.copy(self.table.GetValue(row, col))
            self.table.SetValue(row, col, None)
            self.ForceRefresh()


###########################################################################
## Class DialogFind
###########################################################################


class DialogFind(wx.Dialog):
    colors = (
        (255, 0, 0),  # red
        (0, 0, 255),  # blue
        (255, 165, 0),  # orange
        (0, 128, 0),  # green
        (128, 0, 0),  # maroon
        (255, 0, 255),  # fuchsia magenta
        (128, 0, 128),  # purple
        (165, 42, 42),  # brown
    )

    def __init__(self, target, font, find_data=None):
        wx.Dialog.__init__(
            self,
            None,
            id=wx.ID_ANY,
            title=_("検索／置換"),
            pos=wx.DefaultPosition,
            size=wx.Size(600, 360),
            style=wx.DEFAULT_DIALOG_STYLE | wx.MINIMIZE_BOX | wx.RESIZE_BORDER,
        )
        self.SetSizeHints(wx.DefaultSize, wx.DefaultSize)
        self.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT))
        self.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))

        bSizer1 = wx.BoxSizer(wx.VERTICAL)

        self.grid_find = GridWithCellToolTip(
            self,
            wx.ID_ANY,
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
            name="grid_find",
            table=TableForFind(find_data),
        )
        self.grid_find.SetDefaultCellAlignment(wx.ALIGN_CENTER, wx.ALIGN_CENTER)
        attr = wx.grid.GridCellAttr()
        attr.SetAlignment(wx.ALIGN_LEFT, wx.ALIGN_CENTER)
        self.grid_find.SetColAttr(self.grid_find.table.COL_FIND, attr)
        attr = wx.grid.GridCellAttr()
        attr.SetAlignment(wx.ALIGN_LEFT, wx.ALIGN_CENTER)
        self.grid_find.SetColAttr(self.grid_find.table.COL_REPLACE, attr)
        if font is not None:
            self.grid_find.SetDefaultCellFont(font)
        bSizer1.Add(self.grid_find, 1, wx.EXPAND, 5)

        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)

        self.button_invert_active = wx.Button(
            self, wx.ID_ANY, "!検索対象", wx.DefaultPosition, wx.DefaultSize, 0
        )
        self.button_invert_active.SetToolTip(
            _("選択している行の検索対象のチェックを逆転させます")
        )
        bSizer2.Add(self.button_invert_active, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_invert_re = wx.Button(
            self, wx.ID_ANY, _("!正規表現"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        self.button_invert_re.SetToolTip(
            _("選択している行の正規表現チェックを逆転させます")
        )
        bSizer2.Add(self.button_invert_re, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_insert_find = wx.Button(
            self,
            wx.ID_ANY,
            "+",
            wx.DefaultPosition,
            wx.Size(45, -1),
            0,
            name="igrid_find",
        )
        self.button_insert_find.SetToolTip(_("上に行を追加"))
        bSizer2.Add(self.button_insert_find, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_delete_find = wx.Button(
            self,
            wx.ID_ANY,
            "-",
            wx.DefaultPosition,
            wx.Size(45, -1),
            0,
            name="dgrid_find",
        )
        self.button_delete_find.SetToolTip(_("選択している行を削除"))
        bSizer2.Add(
            self.button_delete_find,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_clear_find = wx.Button(
            self,
            wx.ID_ANY,
            _("リセット"),
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
            name="cgrid_find",
        )
        self.button_clear_find.SetToolTip(_("検索/置換文字列を全て消去します"))
        bSizer2.Add(self.button_clear_find, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_increase_find = wx.Button(
            self,
            wx.ID_ANY,
            "▼",
            wx.DefaultPosition,
            wx.Size(45, -1),
            0,
            name="igrid_find",
        )
        self.button_increase_find.SetToolTip(_("選択している行を下に移動"))
        bSizer2.Add(self.button_increase_find, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_decrease_find = wx.Button(
            self,
            wx.ID_ANY,
            "▲",
            wx.DefaultPosition,
            wx.Size(45, -1),
            0,
            name="dgrid_find",
        )
        self.button_decrease_find.SetToolTip(_("選択している行を上に移動"))
        bSizer2.Add(
            self.button_decrease_find,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_variable = wx.Button(
            self,
            wx.ID_ANY,
            _("変数"),
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
            name="dgrid_find",
        )
        self.button_variable.SetToolTip(
            _("選択している行の文字列にプログラムの変数とみなす正規表現を適用します")
        )
        bSizer2.Add(self.button_variable, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        bSizer1.Add(bSizer2, 0, wx.EXPAND, 5)

        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)

        self.button_colorize = wx.Button(
            self, wx.ID_ANY, _("色で区別"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        self.button_colorize.SetToolTip(_("検索文字列を背景色で区別します"))
        bSizer2.Add(self.button_colorize, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_clear = wx.Button(
            self, wx.ID_ANY, _("色を消す"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        self.button_clear.SetToolTip(_("背景色を消します"))
        bSizer2.Add(self.button_clear, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        bSizer2.Add((0, 0), 1, wx.EXPAND, 5)

        self.checkBox_ignore_case = wx.CheckBox(
            self,
            wx.ID_ANY,
            _("大文字小文字を無視"),
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
        )
        bSizer2.Add(self.checkBox_ignore_case, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.checkBox_rewind = wx.CheckBox(
            self,
            wx.ID_ANY,
            _("最後まで検索したら最初から検索"),
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
        )
        bSizer2.Add(self.checkBox_rewind, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        bSizer1.Add(bSizer2, 0, wx.EXPAND, 5)

        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)

        bSizer2.Add((0, 0), 1, wx.EXPAND, 5)

        self.button_rep_all = wx.Button(
            self, wx.ID_ANY, _("全てを置換"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        self.button_rep_all.SetToolTip(
            _("領域が選択されている場合，その領域内のみ置換します．")
        )
        bSizer2.Add(self.button_rep_all, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_find_prev = wx.Button(
            self, wx.ID_ANY, _("前を検索"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        bSizer2.Add(self.button_find_prev, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_find_next = wx.Button(
            self, wx.ID_ANY, _("次を検索"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        bSizer2.Add(self.button_find_next, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_replace = wx.Button(
            self, wx.ID_ANY, _("置換"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        bSizer2.Add(self.button_replace, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_rep_find = wx.Button(
            self, wx.ID_ANY, _("置換&&次を検索"), wx.DefaultPosition, wx.DefaultSize, 0
        )
        bSizer2.Add(self.button_rep_find, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        bSizer1.Add(bSizer2, 0, wx.EXPAND, 5)

        self.SetSizer(bSizer1)
        self.Layout()

        self.Centre(wx.BOTH)

        # Connect Events
        self.button_invert_active.Bind(
            wx.EVT_BUTTON, self.button_invert_activeOnButtonClick
        )
        self.button_invert_re.Bind(wx.EVT_BUTTON, self.button_invert_reOnButtonClick)
        self.button_insert_find.Bind(
            wx.EVT_BUTTON, self.button_insert_gridOnButtonClick
        )
        self.button_delete_find.Bind(
            wx.EVT_BUTTON, self.button_delete_gridOnButtonClick
        )
        self.button_clear_find.Bind(wx.EVT_BUTTON, self.button_clear_gridOnButtonClick)
        self.button_increase_find.Bind(
            wx.EVT_BUTTON, self.button_increase_gridOnButtonClick
        )
        self.button_decrease_find.Bind(
            wx.EVT_BUTTON, self.button_decrease_gridOnButtonClick
        )
        self.button_variable.Bind(wx.EVT_BUTTON, self.button_variableOnButtonClick)
        self.button_colorize.Bind(wx.EVT_BUTTON, self.button_colorizeOnButtonClick)
        self.button_clear.Bind(wx.EVT_BUTTON, self.button_clearOnButtonClick)
        self.button_rep_all.Bind(wx.EVT_BUTTON, self.button_rep_allOnButtonClick)
        self.button_find_prev.Bind(wx.EVT_BUTTON, self.button_find_prevOnButtonClick)
        self.button_find_next.Bind(wx.EVT_BUTTON, self.button_find_nextOnButtonClick)
        self.button_replace.Bind(wx.EVT_BUTTON, self.button_replaceOnButtonClick)
        self.button_rep_find.Bind(wx.EVT_BUTTON, self.button_rep_findOnButtonClick)

        self.target = target
        self.found = None

    def button_invert_activeOnButtonClick(self, event):
        t = self.grid_find.table
        for i in self.grid_find.GetSelectedRows():
            t.data[i][t.COL_ACTIVE] = not t.data[i][t.COL_ACTIVE]
        self.grid_find.ForceRefresh()

    def button_invert_reOnButtonClick(self, event):
        t = self.grid_find.table
        for i in self.grid_find.GetSelectedRows():
            t.data[i][t.COL_RE] = not t.data[i][t.COL_RE]
        self.grid_find.ForceRefresh()

    def button_insert_gridOnButtonClick(self, event):
        grid = self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        )
        row, col = grid.GetGridCursorRow(), grid.GetGridCursorCol()
        self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        ).InsertRows(row, 1)

    def button_append_gridOnButtonClick(self, event):
        self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        ).AppendRows(1)

    def button_delete_gridOnButtonClick(self, event):
        grid = self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        )
        row, col = grid.GetGridCursorRow(), grid.GetGridCursorCol()
        grid.DeleteRows(row, 1)
        if grid.GetNumberRows() > 0:
            grid.SetGridCursor(min(row, grid.GetNumberRows() - 1), col)

    def button_clear_gridOnButtonClick(self, event):
        grid = self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        )
        grid.ClearGrid()
        grid.ForceRefresh()

    def button_increase_gridOnButtonClick(self, event):
        grid = self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        )
        row, col = grid.GetGridCursorRow(), grid.GetGridCursorCol()
        if row != len(grid.table.data) - 1:
            grid.table.data[row], grid.table.data[row + 1] = (
                grid.table.data[row + 1],
                grid.table.data[row],
            )
            grid.SetGridCursor(row + 1, col)
            self.grid_find.UpdateView()

    def button_decrease_gridOnButtonClick(self, event):
        grid = self.FindWindowByName(
            event.GetEventObject().GetName()[1:], event.GetEventObject().GetParent()
        )
        row, col = grid.GetGridCursorRow(), grid.GetGridCursorCol()
        if row != 0:
            grid.table.data[row], grid.table.data[row - 1] = (
                grid.table.data[row - 1],
                grid.table.data[row],
            )
            grid.SetGridCursor(row - 1, col)
            self.grid_find.UpdateView()

    def button_variableOnButtonClick(self, event):
        t = self.grid_find.table
        row = self.grid_find.GetGridCursorRow()
        t.data[row][t.COL_RE] = True
        #        t.data[row][t.COL_FIND] = (r'([\t\n +\-*/^=(){}\[\],.:;?' + "'" + r'"%&<>\\#~]|^)' +
        #            ('' if t.data[row][t.COL_FIND] is None else t.data[row][t.COL_FIND]) +
        #            r'(?=[\t\n +\-*/^=(){}\[\],.:;?' + "'" + r'"%&<>\\#]|$)')
        #        t.data[row][t.COL_REPLACE] = (r'\1' +
        #            ('' if t.data[row][t.COL_REPLACE] is None else t.data[row][t.COL_REPLACE]))
        t.data[row][t.COL_FIND] = (
            r"\b"
            + ("" if t.data[row][t.COL_FIND] is None else t.data[row][t.COL_FIND])
            + r"\b"
        )
        self.grid_find.ForceRefresh()

    def button_colorizeOnButtonClick(self, event):
        #        self.target.reset_styles()
        v = self.target.GetValue()
        n = 0
        found = []
        for i in self.grid_find.table.data:
            if (
                not i[self.grid_find.table.COL_ACTIVE]
                or i[self.grid_find.table.COL_FIND] is None
            ):
                continue
            if i[self.grid_find.table.COL_RE]:
                m = re.search(i[self.grid_find.table.COL_FIND], v)
                if m:
                    found.append([m.start(), m.end(), i, n])
                    n += 1
            else:
                m = (
                    v.lower().find(i[self.grid_find.table.COL_FIND].lower())
                    if self.checkBox_ignore_case.GetValue()
                    else v.find(i[self.grid_find.table.COL_FIND])
                )
                if m != -1:
                    found.append([m, m + len(i[self.grid_find.table.COL_FIND]), i, n])
                    n += 1
        shift = 0
        while len(found) > 0:
            found.sort(key=lambda x: (x[0], x[3]))
            start, end, i, n = found[0][0], found[0][1], found[0][2], found[0][3]
            j = n % len(self.colors)
            self.target.SetStyle(
                shift + start,
                shift + end,
                wx.TextAttr(
                    wx.BLACK,
                    wx.Colour(
                        self.colors[j][0], self.colors[j][1], self.colors[j][2], 110
                    ),
                ),
            )
            v = v[end:]
            shift += end
            refind = []
            for j in range(len(found)):
                if found[0][0] < end:
                    refind.append((found[0][2], found[0][3]))
                    del found[0]
                else:
                    break
            for j in found:
                j[0] -= end
                j[1] -= end
            for j in refind:
                i, n = j[0], j[1]
                if i[self.grid_find.table.COL_RE]:
                    m = re.search(i[self.grid_find.table.COL_FIND], v)
                    if m:
                        found.append([m.start(), m.end(), i, n])
                else:
                    m = (
                        v.lower().find(i[self.grid_find.table.COL_FIND].lower())
                        if self.checkBox_ignore_case.GetValue()
                        else v.find(i[self.grid_find.table.COL_FIND])
                    )
                    if m != -1:
                        found.append(
                            [m, m + len(i[self.grid_find.table.COL_FIND]), i, n]
                        )

    def button_clearOnButtonClick(self, event):
        self.target.reset_styles()

    def insert_find(self, row, value):
        total_rows = self.grid_find.GetNumberRows()  # 行数が足りない場合
        if row >= total_rows:
            self.grid_find.AppendRows(row - total_rows + 1)
        # 検索文字列がすでにあるかを調べる．
        i = next(
            (
                j
                for j, r in enumerate(self.grid_find.table.data)
                if r[self.grid_find.table.COL_FIND] == value
            ),
            None,
        )
        if i is not None:  # 検索文字列がすでにある場合
            if i == row:
                return
            d = [r for j, r in enumerate(self.grid_find.table.data) if j != i]
            self.grid_find.table.data = (
                d[:row] + [self.grid_find.table.data[i]] + d[row:]
            )
            self.grid_find.UpdateView()
            return
        # 検索文字列がまだない場合
        if self.grid_find.table.data[row][self.grid_find.table.COL_FIND] is not None:
            self.grid_find.table.InsertRows(row, 1)
            self.grid_find.table.SetValue(row, self.grid_find.table.COL_FIND, value)
            self.grid_find.UpdateView(wx.grid.GRIDTABLE_NOTIFY_ROWS_INSERTED, row, 1)
        else:
            self.grid_find.table.SetValue(row, self.grid_find.table.COL_FIND, value)
            self.grid_find.UpdateView()

    def insert_replace(self, row, value):
        total_rows = self.grid_find.GetNumberRows()  # 行数が足りない場合
        if row >= total_rows:
            self.grid_find.AppendRows(row - total_rows + 1)
        # 検索文字列が何であれ，とにかくその行の置換文字列をvalueにする
        self.grid_find.table.SetValue(row, self.grid_find.table.COL_REPLACE, value)
        self.grid_find.UpdateView()

    def button_rep_allOnButtonClick(self, event):
        s = self.target.GetSelection()
        v0 = (
            self.target.GetValue() if s[0] == s[1] else self.target.GetStringSelection()
        )
        n = 0
        found = []
        for i in self.grid_find.table.data:
            if (
                not i[self.grid_find.table.COL_ACTIVE]
                or i[self.grid_find.table.COL_FIND] is None
            ):
                continue
            if i[self.grid_find.table.COL_RE]:
                m = re.search(i[self.grid_find.table.COL_FIND], v0)
                if m:
                    found.append([m.start(), m.end(), i, n])
                    n += 1
            else:
                m = (
                    v0.lower().find(i[self.grid_find.table.COL_FIND].lower())
                    if self.checkBox_ignore_case.GetValue()
                    else v0.find(i[self.grid_find.table.COL_FIND])
                )
                if m != -1:
                    found.append([m, m + len(i[self.grid_find.table.COL_FIND]), i, n])
                    n += 1
        v1 = ""
        while len(found) > 0:
            found.sort(key=lambda x: (x[0], x[3]))
            start, end, i = found[0][0], found[0][1], found[0][2]
            if i[self.grid_find.table.COL_RE]:
                v1 += v0[:start] + re.sub(
                    i[self.grid_find.table.COL_FIND],
                    ""
                    if i[self.grid_find.table.COL_REPLACE] is None
                    else i[self.grid_find.table.COL_REPLACE],
                    v0[start:end],
                )
            else:
                if i[self.grid_find.table.COL_REPLACE] is None:
                    v1 += v0[:start]
                else:
                    v1 += v0[:start] + i[self.grid_find.table.COL_REPLACE]
            v0 = v0[end:]
            refind = []
            for j in range(len(found)):
                if found[0][0] < end:
                    refind.append((found[0][2], found[0][3]))
                    del found[0]
                else:
                    break
            for j in found:
                j[0] -= end
                j[1] -= end
            for j in refind:
                i, n = j[0], j[1]
                if i[self.grid_find.table.COL_RE]:
                    m = re.search(i[self.grid_find.table.COL_FIND], v0)
                    if m:
                        found.append([m.start(), m.end(), i, n])
                else:
                    m = (
                        v0.lower().find(i[self.grid_find.table.COL_FIND].lower())
                        if self.checkBox_ignore_case.GetValue()
                        else v0.find(i[self.grid_find.table.COL_FIND])
                    )
                    if m != -1:
                        found.append(
                            [m, m + len(i[self.grid_find.table.COL_FIND]), i, n]
                        )
        v1 += v0
        if s[0] == s[1]:
            self.target.SetValue(v1)
            self.target.SetInsertionPointEnd()
        else:
            self.target.Replace(s[0], s[1], v1)
            self.target.SetSelection(s[0], s[0] + len(v1))

    def find_prev_between(self, start, end):
        v = self.target.GetValue()
        self.found = None
        for i in self.grid_find.table.data:
            if (
                not i[self.grid_find.table.COL_ACTIVE]
                or i[self.grid_find.table.COL_FIND] is None
            ):
                continue
            if i[self.grid_find.table.COL_RE]:
                m = re.compile(i[self.grid_find.table.COL_FIND]).search(v, start, end)
                if m and (self.found is None or m.start() > self.found[0]):
                    self.found = [m.start(), m.end(), i]
            else:
                m = (
                    v.lower().find(i[self.grid_find.table.COL_FIND].lower(), start, end)
                    if self.checkBox_ignore_case.GetValue()
                    else v.find(i[self.grid_find.table.COL_FIND], start, end)
                )
                if m != -1 and (self.found is None or m > self.found[0]):
                    self.found = [m, m + len(i[self.grid_find.table.COL_FIND]), i]

    def button_find_prevOnButtonClick(self, event):
        end = self.target.GetInsertionPoint()
        for start in range(end - 1, -1, -1):
            self.find_prev_between(start, end)
            if self.found is not None:
                self.target.SetSelection(self.found[0], self.found[1])
                self.target.ShowPosition(self.found[0])
                return
        if self.checkBox_rewind.GetValue():
            end = self.target.GetLastPosition()
            for start in range(end - 1, -1, -1):
                self.find_prev_between(start, end)
                if self.found is not None:
                    self.target.SetSelection(self.found[0], self.found[1])
                    self.target.ShowPosition(self.found[0])
                    return
        print("\a")  # beep

    def find_next_from(self, point):
        v = self.target.GetValue()
        self.found = None
        for i in self.grid_find.table.data:
            if (
                not i[self.grid_find.table.COL_ACTIVE]
                or i[self.grid_find.table.COL_FIND] is None
            ):
                continue
            if i[self.grid_find.table.COL_RE]:
                m = re.compile(i[self.grid_find.table.COL_FIND]).search(v, point)
                if m and (self.found is None or m.start() < self.found[0]):
                    self.found = [m.start(), m.end(), i]
            else:
                m = (
                    v.lower().find(i[self.grid_find.table.COL_FIND].lower(), point)
                    if self.checkBox_ignore_case.GetValue()
                    else v.find(i[self.grid_find.table.COL_FIND], point)
                )
                if m != -1 and (self.found is None or m < self.found[0]):
                    self.found = [m, m + len(i[self.grid_find.table.COL_FIND]), i]

    def button_find_nextOnButtonClick(self, event):
        self.find_next_from(self.target.GetSelection()[1])
        if self.found is not None:
            self.target.SetSelection(self.found[0], self.found[1])
            self.target.ShowPosition(self.found[0])
            return
        elif self.checkBox_rewind.GetValue():
            self.find_next_from(0)
            if self.found is not None:
                self.target.SetSelection(self.found[0], self.found[1])
                self.target.ShowPosition(self.found[0])
                return
        print("\a")  # beep

    def button_replaceOnButtonClick(self, event):
        s = self.target.GetStringSelection()
        if self.found is None or s == "":
            return
        if self.found[2][self.grid_find.table.COL_RE]:
            m = re.match(self.found[2][self.grid_find.table.COL_FIND], s)
            if m and m.end() == len(s):
                if self.found[2][self.grid_find.table.COL_REPLACE] is not None:
                    self.target.WriteText(
                        re.sub(
                            self.found[2][self.grid_find.table.COL_FIND],
                            self.found[2][self.grid_find.table.COL_REPLACE],
                            s,
                        )
                    )
                else:
                    self.target.Remove(*self.target.GetSelection())
        elif (
            self.checkBox_ignore_case.GetValue()
            and s.lower() == self.found[2][self.grid_find.table.COL_FIND].lower()
            or s == self.found[2][self.grid_find.table.COL_FIND]
        ):
            if self.found[2][self.grid_find.table.COL_REPLACE] is not None:
                self.target.WriteText(self.found[2][self.grid_find.table.COL_REPLACE])
            else:
                self.target.Remove(*self.target.GetSelection())

    def button_rep_findOnButtonClick(self, event):
        self.button_replaceOnButtonClick(event)
        self.button_find_nextOnButtonClick(event)

    def __del__(self):
        pass


###########################################################################
## Class FrameMain
###########################################################################


class FrameMain(wx.Frame):
    def __init__(self, parent):
        wx.Frame.__init__(
            self,
            parent,
            id=wx.ID_ANY,
            title="texteditwx (" + version + ") by Python " + platform.python_version(),
            pos=wx.DefaultPosition,
            size=wx.Size(800, 700),
            style=wx.DEFAULT_FRAME_STYLE | wx.TAB_TRAVERSAL,
        )
        self.SetSizeHints(wx.DefaultSize, wx.DefaultSize)
        self.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT))
        self.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))

        def get_platform_monospaced_font():
            if sys.platform == "win32":
                candidates = ["Consolas", "MS Gothic", "Courier New"]
            elif sys.platform == "darwin":  # macOS
                candidates = ["Monaco", "Menlo", "SF Mono"]
            else:  # Linux
                candidates = [
                    "DejaVu Sans Mono",
                    "Liberation Mono",
                    "Ubuntu Mono",
                    "monospace",
                ]
            for font_name in candidates:
                if wx.FontEnumerator.IsValidFacename(font_name):
                    return font_name

        font = wx.Font(
            pointSize=12,
            family=wx.FONTFAMILY_TELETYPE,
            style=wx.FONTSTYLE_NORMAL,
            weight=wx.FONTWEIGHT_NORMAL,
            underline=False,
            faceName=get_platform_monospaced_font(),
        )

        bSizer1 = wx.BoxSizer(wx.VERTICAL)

        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)

        staticText1 = wx.StaticText(
            self, wx.ID_ANY, _("ファイル："), wx.DefaultPosition, wx.DefaultSize, 0
        )
        staticText1.Wrap(-1)
        bSizer2.Add(
            staticText1, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.LEFT, 5
        )

        self.filePicker = wx.FilePickerCtrl(
            self,
            wx.ID_ANY,
            wx.EmptyString,
            _("ファイルを開く"),
            "*.*",
            wx.DefaultPosition,
            wx.DefaultSize,
            wx.FLP_USE_TEXTCTRL | wx.FLP_OPEN | wx.FLP_FILE_MUST_EXIST,
        )
        self.filePicker.SetForegroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
        )
        self.filePicker.SetBackgroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
        )
        self.filePicker.SetToolTip(_("ドラッグ&ドロップで決めることもできます．"))
        self.filePicker.SetDropTarget(MyFileDropTarget(self.filePicker, self))
        bSizer2.Add(
            self.filePicker,
            1,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.char_codes = ("UTF-8", "CP932")
        self.choice_char_code = wx.Choice(
            self, wx.ID_ANY, wx.DefaultPosition, wx.DefaultSize, self.char_codes, 0
        )
        self.choice_char_code.SetSelection(0)
        bSizer2.Add(
            self.choice_char_code,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.LEFT,
            5,
        )

        self.return_codes = ("LF", "CR+LF", "CR")
        self.choice_return_code = wx.Choice(
            self, wx.ID_ANY, wx.DefaultPosition, wx.DefaultSize, self.return_codes, 0
        )
        self.choice_return_code.SetSelection(0)
        bSizer2.Add(self.choice_return_code, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        bSizer1.Add(bSizer2, 0, wx.EXPAND, 5)

        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)

        self.button_plus = wx.Button(
            self, wx.ID_ANY, "+", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_plus.SetToolTip(_("選択部分に足し算を作用させます"))
        bSizer2.Add(self.button_plus, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_minus = wx.Button(
            self, wx.ID_ANY, "-", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_minus.SetToolTip(_("選択部分に引き算を作用させます"))
        bSizer2.Add(
            self.button_minus,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_multiply = wx.Button(
            self, wx.ID_ANY, "*", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_multiply.SetToolTip(_("選択部分にかけ算を作用させます"))
        bSizer2.Add(
            self.button_multiply,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_divide = wx.Button(
            self, wx.ID_ANY, "/", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_divide.SetToolTip(_("選択部分に割り算を作用させます"))
        bSizer2.Add(
            self.button_divide,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_power = wx.Button(
            self, wx.ID_ANY, "^", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_power.SetToolTip(_("選択部分に累乗を作用させます"))
        bSizer2.Add(
            self.button_power,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        staticText1 = wx.StaticText(
            self,
            wx.ID_ANY,
            _("作用させる要素："),
            wx.DefaultPosition,
            wx.DefaultSize,
            0,
        )
        staticText1.Wrap(-1)
        bSizer2.Add(staticText1, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM, 5)
        self.textCtrl_affect = wx.TextCtrl(
            self, wx.ID_ANY, "2", wx.DefaultPosition, wx.Size(60, -1), 0
        )
        if font is not None:
            self.textCtrl_affect.SetFont(font)
            self.textCtrl_affect.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=font))
        bSizer2.Add(
            self.textCtrl_affect,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        self.button_reciprocal = wx.Button(
            self, wx.ID_ANY, "⇅", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_reciprocal.SetToolTip(_("選択部分を逆数にする"))
        bSizer2.Add(self.button_reciprocal, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_exchange_hands = wx.Button(
            self, wx.ID_ANY, "⇄", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_exchange_hands.SetToolTip(_("選択部分の右辺と左辺を入れ替える"))
        bSizer2.Add(
            self.button_exchange_hands,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        bSizer2.Add((0, 0), 1, wx.EXPAND, 5)

        self.button_left_shift = wx.Button(
            self, wx.ID_ANY, "←", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_left_shift.SetToolTip(_("選択している行の左端1文字を削除します"))
        bSizer2.Add(self.button_left_shift, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.button_right_shift = wx.Button(
            self, wx.ID_ANY, "→", wx.DefaultPosition, wx.Size(45, -1), 0
        )
        self.button_right_shift.SetToolTip(_("選択している行の左端に文字を追加します"))
        bSizer2.Add(
            self.button_right_shift,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        staticText1 = wx.StaticText(
            self, wx.ID_ANY, _("追加する文字："), wx.DefaultPosition, wx.DefaultSize, 0
        )
        staticText1.Wrap(-1)
        bSizer2.Add(staticText1, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM, 5)
        self.textCtrl_shift = wx.TextCtrl(
            self, wx.ID_ANY, "# ", wx.DefaultPosition, wx.Size(60, -1), 0
        )
        if font is not None:
            self.textCtrl_shift.SetFont(font)
            self.textCtrl_shift.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=font))
        self.textCtrl_shift.SetToolTip(_("タブには\\t，改行には\\nを入力して下さい．"))
        bSizer2.Add(
            self.textCtrl_shift,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.TOP | wx.BOTTOM | wx.RIGHT,
            5,
        )

        bSizer1.Add(bSizer2, 0, wx.EXPAND, 5)

        self.splitter = wx.SplitterWindow(
            self, wx.ID_ANY, wx.DefaultPosition, wx.DefaultSize, wx.SP_3DSASH
        )
        self.splitter.Bind(wx.EVT_IDLE, self.splitterOnIdle)
        self.splitter.SetMinimumPaneSize(1)

        self.panel1 = wx.Panel(
            self.splitter,
            wx.ID_ANY,
            wx.DefaultPosition,
            wx.DefaultSize,
            wx.TAB_TRAVERSAL,
        )
        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)
        self.textCtrl_edit = MyTextCtrl(
            self.panel1,
            wx.ID_ANY,
            wx.EmptyString,
            wx.DefaultPosition,
            wx.DefaultSize,
            wx.TE_MULTILINE | wx.TE_NOHIDESEL | wx.TE_RICH | wx.TE_PROCESS_TAB,
            font,
        )
        # wx.TE_NOHIDESEL is required to avoid a caret display problem in windows
        # wx.TE_RICH is required to avoid a problem associated with CR+LF
        self.textCtrl_edit.escape_from_shortcut_function = (
            self.menuItem_command_shortcutOnMenuSelection
        )
        bSizer2.Add(self.textCtrl_edit, 1, wx.ALL | wx.EXPAND, 5)
        self.panel1.SetSizer(bSizer2)
        self.panel1.Layout()
        bSizer2.Fit(self.panel1)

        self.panel2 = wx.Panel(
            self.splitter,
            wx.ID_ANY,
            wx.DefaultPosition,
            wx.DefaultSize,
            wx.TAB_TRAVERSAL,
        )
        bSizer2 = wx.BoxSizer(wx.HORIZONTAL)
        self.textCtrl_help = wx.TextCtrl(
            self.panel2,
            wx.ID_ANY,
            self.textCtrl_edit.str_wo_shortcut,
            wx.DefaultPosition,
            wx.DefaultSize,
            wx.TE_MULTILINE | wx.TE_NOHIDESEL | wx.TE_RICH | wx.TE_READONLY,
        )
        # wx.TE_NOHIDESEL is required to avoid a caret display problem in windows
        # wx.TE_RICH is required to avoid a problem associated with CR+LF
        if font is not None:
            self.textCtrl_help.SetFont(font)
            self.textCtrl_help.SetDefaultStyle(wx.TextAttr(wx.NullColour, font=font))
        bSizer2.Add(self.textCtrl_help, 1, wx.ALL | wx.EXPAND, 5)
        self.panel2.SetSizer(bSizer2)
        self.panel2.Layout()
        bSizer2.Fit(self.panel2)

        self.sash_pos = 440
        self.splitter.SplitHorizontally(self.panel1, self.panel2, self.sash_pos)
        bSizer1.Add(self.splitter, 1, wx.EXPAND, 5)

        self.SetSizer(bSizer1)
        self.Layout()

        self.Centre(wx.BOTH)

        self.menubar = wx.MenuBar(0)

        self.menu_file = wx.Menu()
        self.menuItem_open = wx.MenuItem(
            self.menu_file,
            wx.ID_ANY,
            _("開く") + "\tCtrl+O",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_file.Append(self.menuItem_open)
        self.menu_file.AppendSeparator()
        self.menuItem_save = wx.MenuItem(
            self.menu_file,
            wx.ID_ANY,
            _("保存") + "\tCtrl+S",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_file.Append(self.menuItem_save)
        self.menuItem_save_as = wx.MenuItem(
            self.menu_file,
            wx.ID_ANY,
            _("別名で保存") + "\tShift+Ctrl+S",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_file.Append(self.menuItem_save_as)
        self.menu_file.AppendSeparator()
        self.menuItem_quit = wx.MenuItem(
            self.menu_file,
            wx.ID_ANY,
            _("終了") + "\tCtrl+Q",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_file.Append(self.menuItem_quit)
        self.menubar.Append(self.menu_file, _("ファイル") + "(&F)")

        self.menu_edit = wx.Menu()
        self.menuItem_undo = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("取り消す") + "\tCtrl+Z",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_undo)
        self.menuItem_redo = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("やり直す") + "\tShift+Ctrl+Z",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_redo)
        self.menu_edit.AppendSeparator()
        self.menuItem_cut = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("カット") + "\tCtrl+X",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_cut)
        self.menuItem_copy = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("コピー") + "\tCtrl+C",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_copy)
        self.menuItem_paste = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("ペースト") + "\tCtrl+V",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_paste)
        self.menuItem_select_all = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("全てを選択") + "\tCtrl+A",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_select_all)
        self.menu_edit.AppendSeparator()
        self.menuItem_find = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("検索/置換") + "\tCtrl+F",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_find)
        self.menuItem_find_next = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("次を検索") + "\tCtrl+G",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_find_next)
        self.menuItem_find_prev = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("前を検索") + "\tShift+Ctrl+G",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_find_prev)
        self.menuItem_replace = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("置換")
            + "\tCtrl+"
            +
            # MacOS Venturaで，@がShift+;に変換されてしまう問題の対処
            (
                "_"
                if sys.platform == "darwin"
                and int(platform.mac_ver()[0].split(".")[0]) >= 13
                else "="
            ),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_replace)
        self.menuItem_rep_find = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("置換&&次を検索") + "\tCtrl+L",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_rep_find)
        self.menuItem_rep_all = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("全てを置換"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_edit.Append(self.menuItem_rep_all)
        self.menuItem_append_find = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("選択部分を検索に追加") + "\tCtrl+E",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_append_find)
        self.menuItem_append_replace = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("選択部分を置換に追加") + "\tShift+Ctrl+E",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_append_replace)
        self.menu_edit.AppendSeparator()
        self.menuItem_left_shift = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("左端1文字を削除") + "\tCtrl+[",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_left_shift)
        self.menuItem_right_shift = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("左端に文字を追加") + "\tCtrl+]",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_right_shift)
        self.menu_edit.AppendSeparator()
        self.menuItem_delete_trailing_spaces = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("右端の空白を消去"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_delete_trailing_spaces)
        self.menu_edit.AppendSeparator()
        self.menu_transform_chars = wx.Menu()
        self.menuItem_set_upper = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("大文字にする"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_transform_chars.Append(self.menuItem_set_upper)
        self.menuItem_set_lower = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("小文字にする"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_transform_chars.Append(self.menuItem_set_lower)
        self.menuItem_capitalize = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("文章の先頭を大文字にする"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_transform_chars.Append(self.menuItem_capitalize)
        self.menuItem_set_title = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("単語の先頭を大文字にする"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_transform_chars.Append(self.menuItem_set_title)
        self.menuItem_swap_case = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("大文字小文字を入れ替える"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_transform_chars.Append(self.menuItem_swap_case)
        self.menuItem_zenkaku = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("全角にする"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_transform_chars.Append(self.menuItem_zenkaku)
        self.menuItem_hankaku = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("半角にする"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_transform_chars.Append(self.menuItem_hankaku)
        self.menuItem_hankaku_alnum = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("英数字を半角にする"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_transform_chars.Append(self.menuItem_hankaku_alnum)
        self.menu_edit.AppendSubMenu(self.menu_transform_chars, _("文字種の変換"))
        self.menu_line_numbered = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("先頭に行番号を挿入"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menu_line_numbered)
        self.menu_edit.AppendSeparator()
        self.menuItem_bracket = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("括弧でくくられた部分を選択") + "\tCtrl+B",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_bracket)
        self.menu_edit.AppendSeparator()
        self.menuItem_completion = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("補完") + "\tShift+Space",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_completion)
        self.menuItem_completion_backward = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("前の補完候補") + "\tShift+Esc",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_completion_backward)
        self.menu_edit.AppendSeparator()
        self.menuItem_insert_now = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("日時を挿入") + "\tShift+Ctrl+N", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_edit.Append(self.menuItem_insert_now)
        self.menuItem_append_weekday = wx.MenuItem(
            self.menu_edit, wx.ID_ANY, _("曜日を追加") + "\tShift+Ctrl+W", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_edit.Append(self.menuItem_append_weekday)
        self.menu_edit.AppendSeparator()
        self.menuItem_colorize_texts = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("文字に色をつける") + "\tCtrl+D",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_colorize_texts)
        self.menuItem_reset_styles = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _("文字色をリセット") + "\tShift+Ctrl+D",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_reset_styles)
        self.menu_edit.AppendSeparator()
        self.menuItem_insert_return = wx.MenuItem(
            self.menu_edit,
            wx.ID_ANY,
            _(",+-=の後で改行する")
            + "\tCtrl+"
            +
            # MacOS Venturaで，@がShift+2に変換されてしまう問題の対処
            (
                "`"
                if sys.platform == "darwin"
                and int(platform.mac_ver()[0].split(".")[0]) >= 13
                else "@"
            ),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_edit.Append(self.menuItem_insert_return)
        self.menubar.Append(self.menu_edit, _("編集") + "(&E)")

        self.menu_maxima = wx.Menu()
        self.menuItem_evaluate = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            _("評価") + "\tShift+Enter",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_evaluate)
        self.menu_maxima.AppendSeparator()
        self.menuItem_negative = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            _("選択部分に-1をかける") + "\tCtrl+-",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_negative)
        self.menuItem_reciprocal = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            _("選択部分を逆数にする") + "\tCtrl+~",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_reciprocal)
        self.menuItem_exchange_hands = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            _("選択部分の右辺と左辺を入れ替える") + "\tCtrl+|",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_exchange_hands)
        self.menuItem_declare_integer = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            _("選択部分を整数であると仮定する") + "\tCtrl+I",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_declare_integer)
        self.menu_maxima.AppendSeparator()
        self.menuItem_command_shortcut = wx.MenuItem(
            self.menu_maxima,
            wx.ID_ANY,
            self.textCtrl_edit.str_menu_with_shortcut + "\tEsc",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_maxima.Append(self.menuItem_command_shortcut)
        self.menu_maxima.AppendSeparator()
        self.menuItem_reset_maxima = wx.MenuItem(
            self.menu_maxima, wx.ID_ANY, _("リセット"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_maxima.Append(self.menuItem_reset_maxima)
        self.menubar.Append(self.menu_maxima, "Maxima(&M)")

        self.menu_python = wx.Menu()
        self.menuItem_python_header = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("シバンを挿入"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_python_header)
        self.menu_python.AppendSeparator()
        self.menuItem_python_indent = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("字下げ") + "\tCtrl+Right",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_python_indent)
        self.menuItem_python_unindent = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("字上げ") + "\tCtrl+Left",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_python_unindent)
        self.menu_python.AppendSeparator()
        self.menuItem_python_comment = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("コメントアウト") + "\tCtrl+3",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_python_comment)
        self.menuItem_python_uncomment = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("アンコメント") + "\tCtrl+2",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_python_uncomment)
        self.menu_python.AppendSeparator()
        self.menuItem_leading_tab_to_space = wx.MenuItem(
            self.menu_python,
            wx.ID_ANY,
            _("左端のタブを半角スペース4個に変換"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_python.Append(self.menuItem_leading_tab_to_space)
        self.menubar.Append(self.menu_python, "Python(&P)")

        self.menu_OF = wx.Menu()
        self.menuItem_OF_indent = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            _("字下げ") + "\tCtrl+Down",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF.Append(self.menuItem_OF_indent)
        self.menuItem_OF_unindent = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            _("字上げ") + "\tCtrl+Up",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF.Append(self.menuItem_OF_unindent)
        self.menu_OF.AppendSeparator()
        self.menuItem_OF_comment = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            _("コメントアウト") + "\tCtrl+5",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF.Append(self.menuItem_OF_comment)
        self.menuItem_OF_uncomment = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            _("アンコメント") + "\tCtrl+4",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF.Append(self.menuItem_OF_uncomment)
        self.menu_OF.AppendSeparator()
        self.menuItem_leading_space_to_tab = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            _("左端の空白4個をタブに変換"),
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF.Append(self.menuItem_leading_space_to_tab)
        self.menu_OF.AppendSeparator()
        self.menu_OF_bc = wx.Menu()
        self.menu_OF_bc_C = wx.Menu()
        self.menuItem_OF_calculated = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "calculated", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_C.Append(self.menuItem_OF_calculated)
        self.menuItem_OF_compressible_alphatWallFunction = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "compressible::alphatWallFunction",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_C.Append(self.menuItem_OF_compressible_alphatWallFunction)
        self.menuItem_OF_compressible_turbulentTemperatureCoupledBaffleMixed = (
            wx.MenuItem(
                self.menu_OF,
                wx.ID_ANY,
                "compressible::turbulentTemperatureCoupledBaffleMixed",
                wx.EmptyString,
                wx.ITEM_NORMAL,
            )
        )
        self.menu_OF_bc_C.Append(
            self.menuItem_OF_compressible_turbulentTemperatureCoupledBaffleMixed
        )
        self.menuItem_OF_compressible_turbulentTemperatureRadCoupledMixed = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "compressible::turbulentTemperatureRadCoupledMixed",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_C.Append(
            self.menuItem_OF_compressible_turbulentTemperatureRadCoupledMixed
        )
        self.menuItem_OF_constantAlphaContactAngle = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "constantAlphaContactAngle",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_C.Append(self.menuItem_OF_constantAlphaContactAngle)
        self.menuItem_OF_cyclic = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "cyclic", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_C.Append(self.menuItem_OF_cyclic)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_C, _("Cで始まるもの"))
        self.menu_OF_bc_E = wx.Menu()
        self.menuItem_OF_empty = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "empty", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_E.Append(self.menuItem_OF_empty)
        self.menuItem_OF_epsilonWallFunction = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "epsilonWallFunction",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_E.Append(self.menuItem_OF_epsilonWallFunction)
        self.menuItem_OF_externalWallHeatFluxTemperature = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "externalWallHeatFluxTemperature",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_E.Append(self.menuItem_OF_externalWallHeatFluxTemperature)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_E, _("Eで始まるもの"))
        self.menu_OF_bc_F = wx.Menu()
        self.menuItem_OF_fixedFluxPressure = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "fixedFluxPressure", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_fixedFluxPressure)
        self.menuItem_OF_fixedGradient = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "fixedGradient", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_fixedGradient)
        self.menuItem_OF_fixedValue = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "fixedValue", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_fixedValue)
        self.menuItem_OF_flowRateInletVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "flowRateInletVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_flowRateInletVelocity)
        self.menuItem_OF_freestreamPressure = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "freestreamPressure",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_freestreamPressure)
        self.menuItem_OF_freestreamVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "freestreamVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_F.Append(self.menuItem_OF_freestreamVelocity)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_F, _("Fで始まるもの"))
        self.menu_OF_bc_G = wx.Menu()
        self.menuItem_OF_greyDiffusiveRadiationViewFactor = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "greyDiffusiveRadiationViewFactor",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_G.Append(self.menuItem_OF_greyDiffusiveRadiationViewFactor)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_G, _("Gで始まるもの"))
        self.menu_OF_bc_I = wx.Menu()
        self.menuItem_OF_inletOutlet = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "inletOutlet", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_I.Append(self.menuItem_OF_inletOutlet)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_I, _("Iで始まるもの"))
        self.menu_OF_bc_K = wx.Menu()
        self.menuItem_OF_kqRWallFunction = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "kqRWallFunction", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_K.Append(self.menuItem_OF_kqRWallFunction)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_K, _("Kで始まるもの"))
        self.menu_OF_bc_M = wx.Menu()
        self.menuItem_OF_movingWallVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "movingWallVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_M.Append(self.menuItem_OF_movingWallVelocity)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_M, _("Mで始まるもの"))
        self.menu_OF_bc_N = wx.Menu()
        self.menuItem_OF_nutkRoughWallFunction = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "nutkRoughWallFunction",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_N.Append(self.menuItem_OF_nutkRoughWallFunction)
        self.menuItem_OF_nutkWallFunction = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "nutkWallFunction", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_N.Append(self.menuItem_OF_nutkWallFunction)
        self.menuItem_OF_nutUWallFunction = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "nutUWallFunction", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_N.Append(self.menuItem_OF_nutUWallFunction)
        self.menuItem_OF_noSlip = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "noSlip", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_N.Append(self.menuItem_OF_noSlip)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_N, _("Nで始まるもの"))
        self.menu_OF_bc_O = wx.Menu()
        self.menuItem_OF_omegaWallFunction = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "omegaWallFunction", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_O.Append(self.menuItem_OF_omegaWallFunction)
        self.menuItem_OF_outletInlet = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "outletInlet", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_O.Append(self.menuItem_OF_outletInlet)
        self.menuItem_OF_outletPhaseMeanVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "outletPhaseMeanVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_O.Append(self.menuItem_OF_outletPhaseMeanVelocity)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_O, _("Oで始まるもの"))
        self.menu_OF_bc_P = wx.Menu()
        self.menuItem_OF_pressureInletOutletVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "pressureInletOutletVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_P.Append(self.menuItem_OF_pressureInletOutletVelocity)
        self.menuItem_OF_prghPressure = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "prghPressure", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_P.Append(self.menuItem_OF_prghPressure)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_P, _("Pで始まるもの"))
        self.menu_OF_bc_R = wx.Menu()
        self.menuItem_OF_rotatingWallVelocity = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "rotatingWallVelocity",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_R.Append(self.menuItem_OF_rotatingWallVelocity)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_R, _("Rで始まるもの"))
        self.menu_OF_bc_S = wx.Menu()
        self.menuItem_OF_slip = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "slip", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_S.Append(self.menuItem_OF_slip)
        self.menuItem_OF_surfaceNormalFixedValue = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "surfaceNormalFixedValue",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_S.Append(self.menuItem_OF_surfaceNormalFixedValue)
        self.menuItem_OF_symmetry = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "symmetry", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_S.Append(self.menuItem_OF_symmetry)
        self.menuItem_OF_symmetryPlane = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "symmetryPlane", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_S.Append(self.menuItem_OF_symmetryPlane)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_S, _("Sで始まるもの"))
        self.menu_OF_bc_T = wx.Menu()
        self.menuItem_OF_totalPressure = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "totalPressure", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_T.Append(self.menuItem_OF_totalPressure)
        self.menuItem_OF_turbulentIntensityKineticEnergyInlet = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "turbulentIntensityKineticEnergyInlet",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_T.Append(self.menuItem_OF_turbulentIntensityKineticEnergyInlet)
        self.menuItem_OF_turbulentMixingLengthDissipationRateInlet = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "turbulentMixingLengthDissipationRateInlet",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_T.Append(
            self.menuItem_OF_turbulentMixingLengthDissipationRateInlet
        )
        self.menuItem_OF_turbulentMixingLengthFrequencyInlet = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "turbulentMixingLengthFrequencyInlet",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_T.Append(self.menuItem_OF_turbulentMixingLengthFrequencyInlet)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_T, _("Tで始まるもの"))
        self.menu_OF_bc_V = wx.Menu()
        self.menuItem_OF_variableHeightFlowRate = wx.MenuItem(
            self.menu_OF,
            wx.ID_ANY,
            "variableHeightFlowRate",
            wx.EmptyString,
            wx.ITEM_NORMAL,
        )
        self.menu_OF_bc_V.Append(self.menuItem_OF_variableHeightFlowRate)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_V, _("Vで始まるもの"))
        self.menu_OF_bc_Z = wx.Menu()
        self.menuItem_OF_zeroGradient = wx.MenuItem(
            self.menu_OF, wx.ID_ANY, "zeroGradient", wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_OF_bc_Z.Append(self.menuItem_OF_zeroGradient)
        self.menu_OF_bc.AppendSubMenu(self.menu_OF_bc_Z, _("Zで始まるもの"))
        self.menu_OF.AppendSubMenu(self.menu_OF_bc, _("境界条件の雛形"))
        self.menubar.Append(self.menu_OF, "OpenFOAM(&O)")

        self.menu_help = wx.Menu()
        self.menuItem_update = wx.MenuItem(
            self.menu_help, wx.ID_ANY, _("アップデート"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_help.Append(self.menuItem_update)
        self.menuItem_movie = wx.MenuItem(
            self.menu_help, wx.ID_ANY, _("使い方の動画"), wx.EmptyString, wx.ITEM_NORMAL
        )
        self.menu_help.Append(self.menuItem_movie)
        self.menubar.Append(self.menu_help, _("ヘルプ") + "(&H)")

        self.SetMenuBar(self.menubar)

        # Connect Events
        self.Bind(wx.EVT_CLOSE, self.FrameMainOnClose)
        self.filePicker.Bind(wx.EVT_FILEPICKER_CHANGED, self.OnFileChanged)
        self.button_left_shift.Bind(
            wx.EVT_BUTTON, self.menuItem_left_shiftOnMenuSelection
        )
        self.button_right_shift.Bind(
            wx.EVT_BUTTON, self.menuItem_right_shiftOnMenuSelection
        )
        self.button_plus.Bind(wx.EVT_BUTTON, self.button_plusOnButtonClick)
        self.button_minus.Bind(wx.EVT_BUTTON, self.button_minusOnButtonClick)
        self.button_multiply.Bind(wx.EVT_BUTTON, self.button_multiplyOnButtonClick)
        self.button_divide.Bind(wx.EVT_BUTTON, self.button_divideOnButtonClick)
        self.button_power.Bind(wx.EVT_BUTTON, self.button_powerOnButtonClick)
        self.button_reciprocal.Bind(
            wx.EVT_BUTTON, self.menuItem_reciprocalOnMenuSelection
        )
        self.button_exchange_hands.Bind(
            wx.EVT_BUTTON, self.menuItem_exchange_handsOnMenuSelection
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_openOnMenuSelection,
            id=self.menuItem_open.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_saveOnMenuSelection,
            id=self.menuItem_save.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_save_asOnMenuSelection,
            id=self.menuItem_save_as.GetId(),
        )
        self.Bind(wx.EVT_MENU, self.FrameMainOnClose, id=self.menuItem_quit.GetId())
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_undoOnMenuSelection,
            id=self.menuItem_undo.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_redoOnMenuSelection,
            id=self.menuItem_redo.GetId(),
        )
        self.Bind(
            wx.EVT_MENU, self.menuItem_cutOnMenuSelection, id=self.menuItem_cut.GetId()
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_copyOnMenuSelection,
            id=self.menuItem_copy.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_pasteOnMenuSelection,
            id=self.menuItem_paste.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_select_allOnMenuSelection,
            id=self.menuItem_select_all.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_findOnMenuSelection,
            id=self.menuItem_find.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_find_nextOnMenuSelection,
            id=self.menuItem_find_next.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_find_prevOnMenuSelection,
            id=self.menuItem_find_prev.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_replaceOnMenuSelection,
            id=self.menuItem_replace.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_rep_findOnMenuSelection,
            id=self.menuItem_rep_find.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_rep_allOnMenuSelection,
            id=self.menuItem_rep_all.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_append_findOnMenuSelection,
            id=self.menuItem_append_find.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_append_replaceOnMenuSelection,
            id=self.menuItem_append_replace.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_left_shiftOnMenuSelection,
            id=self.menuItem_left_shift.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_right_shiftOnMenuSelection,
            id=self.menuItem_right_shift.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_delete_trailing_spacesOnMenuSelection,
            id=self.menuItem_delete_trailing_spaces.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_set_upperOnMenuSelection,
            id=self.menuItem_set_upper.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_set_lowerOnMenuSelection,
            id=self.menuItem_set_lower.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_capitalizeOnMenuSelection,
            id=self.menuItem_capitalize.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_set_titleOnMenuSelection,
            id=self.menuItem_set_title.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_swap_caseOnMenuSelection,
            id=self.menuItem_swap_case.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_zenkakuOnMenuSelection,
            id=self.menuItem_zenkaku.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_hankakuOnMenuSelection,
            id=self.menuItem_hankaku.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_hankaku_alnumOnMenuSelection,
            id=self.menuItem_hankaku_alnum.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_line_numberedOnMenuSelection,
            id=self.menu_line_numbered.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_bracketOnMenuSelection,
            id=self.menuItem_bracket.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_completionOnMenuSelection,
            id=self.menuItem_completion.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_completion_backwardOnMenuSelection,
            id=self.menuItem_completion_backward.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_insert_nowOnMenuSelection,
            id=self.menuItem_insert_now.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_append_weekdayOnMenuSelection,
            id=self.menuItem_append_weekday.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_colorize_textsOnMenuSelection,
            id=self.menuItem_colorize_texts.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_reset_stylesOnMenuSelection,
            id=self.menuItem_reset_styles.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_insert_returnOnMenuSelection,
            id=self.menuItem_insert_return.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_evaluateOnMenuSelection,
            id=self.menuItem_evaluate.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_negativeOnMenuSelection,
            id=self.menuItem_negative.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_reciprocalOnMenuSelection,
            id=self.menuItem_reciprocal.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_exchange_handsOnMenuSelection,
            id=self.menuItem_exchange_hands.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_declare_integerOnMenuSelection,
            id=self.menuItem_declare_integer.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_command_shortcutOnMenuSelection,
            id=self.menuItem_command_shortcut.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_reset_maximaOnMenuSelection,
            id=self.menuItem_reset_maxima.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_python_headerOnMenuSelection,
            id=self.menuItem_python_header.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_python_indentOnMenuSelection,
            id=self.menuItem_python_indent.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_python_unindentOnMenuSelection,
            id=self.menuItem_python_unindent.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_python_commentOnMenuSelection,
            id=self.menuItem_python_comment.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_python_uncommentOnMenuSelection,
            id=self.menuItem_python_uncomment.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_leading_tab_to_spaceOnMenuSelection,
            id=self.menuItem_leading_tab_to_space.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_indentOnMenuSelection,
            id=self.menuItem_OF_indent.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_unindentOnMenuSelection,
            id=self.menuItem_OF_unindent.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_commentOnMenuSelection,
            id=self.menuItem_OF_comment.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_uncommentOnMenuSelection,
            id=self.menuItem_OF_uncomment.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_leading_space_to_tabOnMenuSelection,
            id=self.menuItem_leading_space_to_tab.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_calculatedOnMenuSelection,
            id=self.menuItem_OF_calculated.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_compressible_alphatWallFunctionOnMenuSelection,
            id=self.menuItem_OF_compressible_alphatWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_compressible_turbulentTemperatureCoupledBaffleMixedOnMenuSelection,
            id=self.menuItem_OF_compressible_turbulentTemperatureCoupledBaffleMixed.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_compressible_turbulentTemperatureRadCoupledMixedOnMenuSelection,
            id=self.menuItem_OF_compressible_turbulentTemperatureRadCoupledMixed.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_constantAlphaContactAngleOnMenuSelection,
            id=self.menuItem_OF_constantAlphaContactAngle.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_cyclicOnMenuSelection,
            id=self.menuItem_OF_cyclic.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_emptyOnMenuSelection,
            id=self.menuItem_OF_empty.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_epsilonWallFunctionOnMenuSelection,
            id=self.menuItem_OF_epsilonWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_externalWallHeatFluxTemperatureOnMenuSelection,
            id=self.menuItem_OF_externalWallHeatFluxTemperature.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_fixedFluxPressureOnMenuSelection,
            id=self.menuItem_OF_fixedFluxPressure.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_fixedGradientyOnMenuSelection,
            id=self.menuItem_OF_fixedGradient.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_fixedValueOnMenuSelection,
            id=self.menuItem_OF_fixedValue.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_flowRateInletVelocityOnMenuSelection,
            id=self.menuItem_OF_flowRateInletVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_freestreamPressureOnMenuSelection,
            id=self.menuItem_OF_freestreamPressure.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_freestreamVelocityOnMenuSelection,
            id=self.menuItem_OF_freestreamVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_greyDiffusiveRadiationViewFactorOnMenuSelection,
            id=self.menuItem_OF_greyDiffusiveRadiationViewFactor.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_inletOutletOnMenuSelection,
            id=self.menuItem_OF_inletOutlet.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_kqRWallFunctionOnMenuSelection,
            id=self.menuItem_OF_kqRWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_movingWallVelocityOnMenuSelection,
            id=self.menuItem_OF_movingWallVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_nutkRoughWallFunctionOnMenuSelection,
            id=self.menuItem_OF_nutkRoughWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_nutkWallFunctionOnMenuSelection,
            id=self.menuItem_OF_nutkWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_nutUWallFunctionOnMenuSelection,
            id=self.menuItem_OF_nutUWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_noSlipOnMenuSelection,
            id=self.menuItem_OF_noSlip.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_omegaWallFunctionOnMenuSelection,
            id=self.menuItem_OF_omegaWallFunction.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_outletInletOnMenuSelection,
            id=self.menuItem_OF_outletInlet.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_outletPhaseMeanVelocityOnMenuSelection,
            id=self.menuItem_OF_outletPhaseMeanVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_pressureInletOutletVelocityOnMenuSelection,
            id=self.menuItem_OF_pressureInletOutletVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_prghPressureOnMenuSelection,
            id=self.menuItem_OF_prghPressure.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_rotatingWallVelocityOnMenuSelection,
            id=self.menuItem_OF_rotatingWallVelocity.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_slipOnMenuSelection,
            id=self.menuItem_OF_slip.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_surfaceNormalFixedValueOnMenuSelection,
            id=self.menuItem_OF_surfaceNormalFixedValue.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_symmetryOnMenuSelection,
            id=self.menuItem_OF_symmetry.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_symmetryPlaneOnMenuSelection,
            id=self.menuItem_OF_symmetryPlane.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_totalPressureOnMenuSelection,
            id=self.menuItem_OF_totalPressure.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_turbulentIntensityKineticEnergyInletOnMenuSelection,
            id=self.menuItem_OF_turbulentIntensityKineticEnergyInlet.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_turbulentMixingLengthDissipationRateInletOnMenuSelection,
            id=self.menuItem_OF_turbulentMixingLengthDissipationRateInlet.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_turbulentMixingLengthFrequencyInletOnMenuSelection,
            id=self.menuItem_OF_turbulentMixingLengthFrequencyInlet.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_variableHeightFlowRateOnMenuSelection,
            id=self.menuItem_OF_variableHeightFlowRate.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_OF_zeroGradientOnMenuSelection,
            id=self.menuItem_OF_zeroGradient.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_updateOnMenuSelection,
            id=self.menuItem_update.GetId(),
        )
        self.Bind(
            wx.EVT_MENU,
            self.menuItem_movieOnMenuSelection,
            id=self.menuItem_movie.GetId(),
        )

        self.backup_path = correct_file_name_in_unicode(
            os.path.join(
                os.path.dirname(os.path.realpath(decode_if_necessary(__file__))),
                "backup_texteditwx.txt",
            )
        )  # unicode
        if os.path.isfile(self.backup_path):
            with codecs.open(self.backup_path, "r", encoding="UTF-8") as f:
                backup = ast.literal_eval(
                    "{" + f.read() + "\n}"
                )  # '\n}'の'\n'は最終行がコメントの時に必要
        else:
            backup = {}
        backup.setdefault("find_data", None)
        self.cwd = correct_file_name_in_unicode(
            decode_if_necessary(os.getcwd())
        )  # unicode
        self.filePicker.SetInitialDirectory(self.cwd)

        self.dialog_find = DialogFind(self.textCtrl_edit, font, backup["find_data"])
        self.textCtrl_edit.SetFocus()
        if sys.platform != "darwin":
            locale.setlocale(
                locale.LC_TIME, "C"
            )  # required for a format '%p' (AM/PM) in strftime

    def __del__(self):
        pass

    def splitterOnIdle(self, event):
        self.splitter.SetSashPosition(self.sash_pos)
        self.splitter.Unbind(wx.EVT_IDLE)

    def save_backup(self):
        if os.path.isfile(self.backup_path):
            with open(self.backup_path, "r") as f:
                backup = ast.literal_eval(
                    "{" + f.read() + "\n}"
                )  # '\n}'の'\n'は最終行がコメントの時に必要
        else:
            backup = {}
        backup["find_data"] = self.dialog_find.grid_find.table.DataString()
        with codecs.open(self.backup_path, "w", encoding="UTF-8") as f:
            for k, v in backup.items():
                f.write("'{}': {},\n".format(k, v))

    def FrameMainOnClose(self, event):
        self.save_backup()
        if self.textCtrl_edit.IsModified():
            with wx.MessageDialog(
                self,
                _("書類を保存しますか？")
                if self.filePicker.GetPath() == ""
                else _("書類を ") + self.filePicker.GetPath() + _(" に保存しますか？"),
                _("保存"),
                style=wx.YES_NO | wx.CANCEL | wx.ICON_EXCLAMATION,
            ) as md:
                r = md.ShowModal()
            if r == wx.ID_YES:
                self.menuItem_saveOnMenuSelection(None)
            elif r == wx.ID_CANCEL:
                return
        quit()

    def OnFileChanged(self, event):
        p = correct_file_name_in_unicode(event.GetEventObject().GetPath())  # unicode
        event.GetEventObject().SetPath(p)
        if (
            os.path.isfile(p)
            and event.GetEventObject().GetWindowStyle() & wx.FLP_FILE_MUST_EXIST
        ):
            self.load_doc(p)

    def load_doc(self, path):
        path = correct_file_name_in_unicode(path)  # unicode
        char_code, return_code = self.textCtrl_edit.LoadFile(path)
        self.choice_char_code.SetSelection(self.char_codes.index(char_code))
        self.choice_return_code.SetSelection(self.return_codes.index(return_code))
        self.filePicker.SetPath(path)
        self.cwd = os.path.dirname(path)
        self.filePicker.SetInitialDirectory(self.cwd)

    def button_plusOnButtonClick(self, event):
        self.textCtrl_edit.plus(self.textCtrl_affect.GetValue())

    def button_minusOnButtonClick(self, event):
        self.textCtrl_edit.plus("-(" + self.textCtrl_affect.GetValue() + ")")

    def button_multiplyOnButtonClick(self, event):
        self.textCtrl_edit.multiply(self.textCtrl_affect.GetValue())

    def button_divideOnButtonClick(self, event):
        self.textCtrl_edit.multiply("1/(" + self.textCtrl_affect.GetValue() + ")")

    def button_powerOnButtonClick(self, event):
        self.textCtrl_edit.power(self.textCtrl_affect.GetValue())

    def menuItem_openOnMenuSelection(self, event):
        with wx.FileDialog(
            self, _("ファイルを開く"), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        ) as fd:
            fd.SetDirectory(self.cwd)
            if fd.ShowModal() == wx.ID_CANCEL:
                return
            self.load_doc(fd.GetPath())

    def save_commands(self, path):
        self.save_backup()
        path = correct_file_name_in_unicode(path)  # unicode
        with codecs.open(
            path, "wb", encoding=self.char_codes[self.choice_char_code.GetSelection()]
        ) as f:
            v = self.textCtrl_edit.GetValue()
            return_code = self.return_codes[self.choice_return_code.GetSelection()]
            if return_code == "CR+LF":
                v = v.replace("\n", "\r\n")
            elif return_code == "CR":
                v = v.replace("\n", "\r")
            f.write(v)
        # self.textCtrl_edit.SaveFile(path) used in windows includes CR in return codes
        self.filePicker.SetPath(path)
        self.textCtrl_edit.SetModified(False)

    def menuItem_saveOnMenuSelection(self, event):
        if self.filePicker.GetPath() == "":
            self.menuItem_save_asOnMenuSelection(event)
        else:
            self.save_commands(self.filePicker.GetPath())

    def menuItem_save_asOnMenuSelection(self, event):
        with wx.FileDialog(
            self,
            _("ファイルを保存"),
            wildcard="All files (*)|*",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        ) as fd:
            fd.SetDirectory(self.cwd)
            fd.SetFilename("Untitled.txt")
            if fd.ShowModal() == wx.ID_CANCEL:
                return
            self.save_commands(fd.GetPath())

    def menuItem_undoOnMenuSelection(self, event):
        try:
            self.FindFocus().Undo()
        except:
            pass

    def menuItem_redoOnMenuSelection(self, event):
        try:
            self.FindFocus().Redo()
        except:
            pass

    def menuItem_cutOnMenuSelection(self, event):
        try:
            self.FindFocus().Cut()
        except:
            pass

    def menuItem_copyOnMenuSelection(self, event):
        try:
            self.FindFocus().Copy()
        except:
            pass

    def menuItem_pasteOnMenuSelection(self, event):
        try:
            self.FindFocus().Paste()
        except:
            pass

    def menuItem_select_allOnMenuSelection(self, event):
        try:
            self.FindFocus().SelectAll()
        except:
            pass

    def menuItem_findOnMenuSelection(self, event):
        self.dialog_find.Show()
        self.dialog_find.Raise()
        self.dialog_find.grid_find.SetGridCursor(
            0, self.dialog_find.grid_find.table.COL_FIND
        )

    def menuItem_find_nextOnMenuSelection(self, event):
        self.dialog_find.button_find_nextOnButtonClick(event)

    def menuItem_find_prevOnMenuSelection(self, event):
        self.dialog_find.button_find_prevOnButtonClick(event)

    def menuItem_replaceOnMenuSelection(self, event):
        self.dialog_find.button_replaceOnButtonClick(event)

    def menuItem_rep_findOnMenuSelection(self, event):
        self.dialog_find.button_rep_findOnButtonClick(event)

    def menuItem_rep_allOnMenuSelection(self, event):
        self.dialog_find.button_rep_allOnButtonClick(event)

    def menuItem_append_findOnMenuSelection(self, event):
        s = self.textCtrl_edit.GetStringSelection()
        if s != "":
            self.dialog_find.insert_find(0, s)

    def menuItem_append_replaceOnMenuSelection(self, event):
        s = self.textCtrl_edit.GetStringSelection()
        if s != "":
            self.dialog_find.insert_replace(0, s)

    def menuItem_left_shiftOnMenuSelection(self, event):
        self.textCtrl_edit.unindent()

    def menuItem_right_shiftOnMenuSelection(self, event):
        self.textCtrl_edit.indent(self.textCtrl_shift.GetValue())

    def menuItem_delete_trailing_spacesOnMenuSelection(self, event):
        self.textCtrl_edit.delete_trailing_spaces()

    def menuItem_set_upperOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("upper")

    def menuItem_set_lowerOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("lower")

    def menuItem_capitalizeOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("capitalize")

    def menuItem_set_titleOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("title")

    def menuItem_swap_caseOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("swapcase")

    def menuItem_zenkakuOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("zenkaku")

    def menuItem_hankakuOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("hankaku")

    def menuItem_hankaku_alnumOnMenuSelection(self, event):
        self.textCtrl_edit.transform_chars("hankaku_alnum")

    def menuItem_line_numberedOnMenuSelection(self, event):
        self.textCtrl_edit.line_numbered(head=True, prefix="", suffix=": ")

    def menuItem_bracketOnMenuSelection(self, event):
        self.textCtrl_edit.select_bracket((("(", ")"), ("{", "}"), ("[", "]")))

    def menuItem_completionOnMenuSelection(self, event):
        if self.textCtrl_edit.HasFocus():
            self.textCtrl_edit.completion()
        else:
            event.Skip()

    def menuItem_completion_backwardOnMenuSelection(self, event):
        if (
            self.textCtrl_edit.HasFocus()
            and self.textCtrl_edit.completion_from is not None
        ):
            self.textCtrl_edit.completion_backward()
        else:
            event.Skip()

    def menuItem_insert_nowOnMenuSelection(self, event):
        self.textCtrl_edit.insert_now()

    def menuItem_append_weekdayOnMenuSelection(self, event):
        self.textCtrl_edit.append_weekday()

    def menuItem_colorize_textsOnMenuSelection(self, event):
        self.textCtrl_edit.colorize_texts(
            parentheses=(("(", ")"), ("{", "}"), ("[", "]")),
            literals=(('"', '"'), ("'", "'")),
            literal_escape="\\",
            line_comments=("#", "//"),
        )

    def menuItem_reset_stylesOnMenuSelection(self, event):
        self.textCtrl_edit.reset_styles()

    def menuItem_insert_returnOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            re.sub(
                r"^([+\-])\n",
                r"\1",
                self.textCtrl_edit.re_sub_in_top_level(
                    r"([,+\-=])\s*",
                    "\\1\n",
                    parentheses=(("(", ")"), ("{", "}"), ("[", "]")),
                    literals=(('"', '"'), ("'", "'")),
                    literal_escape="\\",
                    line_comments=("#", "//"),
                ),
            )
        )

    def menuItem_evaluateOnMenuSelection(self, event):
        self.textCtrl_edit.send_commands_to_maxima()

    def menuItem_negativeOnMenuSelection(self, event):
        self.textCtrl_edit.set_negative()

    def menuItem_reciprocalOnMenuSelection(self, event):
        self.textCtrl_edit.set_reciprocal()

    def menuItem_exchange_handsOnMenuSelection(self, event):
        self.textCtrl_edit.exchange_hands()

    def menuItem_declare_integerOnMenuSelection(self, event):
        self.textCtrl_edit.declare_integer()

    def menuItem_command_shortcutOnMenuSelection(self, event):
        if self.textCtrl_edit.shortcut:
            self.textCtrl_edit.shortcut = False
            self.textCtrl_help.SetValue(self.textCtrl_edit.str_wo_shortcut)
            self.menuItem_command_shortcut.SetItemLabel(
                self.textCtrl_edit.str_menu_with_shortcut + "\tEsc"
            )
        else:
            self.textCtrl_edit.shortcut = True
            self.textCtrl_help.SetValue(self.textCtrl_edit.str_with_shortcut)
            self.menuItem_command_shortcut.SetItemLabel(
                self.textCtrl_edit.str_menu_wo_shortcut + "\tEsc"
            )

    def menuItem_reset_maximaOnMenuSelection(self, event):
        self.textCtrl_edit.reset_maxima()

    def menuItem_python_headerOnMenuSelection(self, event):
        self.textCtrl_edit.SetInsertionPoint(0)
        self.textCtrl_edit.WriteText(
            "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n\nif __name__ == '__main__':"
        )

    def menuItem_python_indentOnMenuSelection(self, event):
        self.textCtrl_edit.indent("    ")

    def menuItem_python_unindentOnMenuSelection(self, event):
        self.textCtrl_edit.unindent("    ")

    def menuItem_python_commentOnMenuSelection(self, event):
        self.textCtrl_edit.indent("#")

    def menuItem_python_uncommentOnMenuSelection(self, event):
        self.textCtrl_edit.unindent("#")

    def menuItem_leading_tab_to_spaceOnMenuSelection(self, event):
        self.textCtrl_edit.change_leading_tab_to_space()

    def menuItem_OF_indentOnMenuSelection(self, event):
        self.textCtrl_edit.indent("\t")

    def menuItem_OF_unindentOnMenuSelection(self, event):
        self.textCtrl_edit.unindent("\t")

    def menuItem_OF_commentOnMenuSelection(self, event):
        self.textCtrl_edit.indent("//")

    def menuItem_OF_uncommentOnMenuSelection(self, event):
        self.textCtrl_edit.unindent("//")

    def menuItem_leading_space_to_tabOnMenuSelection(self, event):
        self.textCtrl_edit.change_leading_space_to_tab()

    def menuItem_OF_calculatedOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "calculated",
                    "他の変数から計算可能であることを表す．\n壁面でない境界におけるnutの境界条件としてよく使われる．",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/basic/calculated",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_compressible_alphatWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "compressible::alphatWallFunction",
                    "alphat = mut/Prt（mut: 乱流粘性係数）から壁面乱流温度拡散率を計算する．",
                    "Prt 0.85; // 乱流プラントル数\nvalue $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/compressible/turbulentFluidThermoModels/derivedFvPatchFields/"
                    + "wallFunctions/alphatWallFunctions/alphatWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_compressible_turbulentTemperatureCoupledBaffleMixedOnMenuSelection(
        self, event
    ):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "compressible::turbulentTemperatureCoupledBaffleMixed",
                    "境界の両側で熱流束が一致するように温度Tを決める．\n"
                    + "-kappa*(T_boundary - T)/delta =\n  -kappa_nbr*(T_nbr - T_boundary)/delta_nbr",
                    "Tnbr T; // 隣接する場の名前．普通はT．\n"
                    + "kappaMethod fluidThermo; // 境界内側の熱伝導率を指定\n// 流体側の境界ならfluidThermo，個体側の境界ならsolidThermo\n"
                    + "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/compressible/turbulentFluidThermoModels/derivedFvPatchFields/"
                    + "turbulentTemperatureCoupledBaffleMixed",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_compressible_turbulentTemperatureRadCoupledMixedOnMenuSelection(
        self, event
    ):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "compressible::turbulentTemperatureRadCoupledMixed",
                    "熱ふく射も含めて，境界の両側で熱流束が一致するように温度Tを決める．\n"
                    + "-kappa*(T_boundary - T)/delta + qr =\n  -kappa_nbr*(T_nbr - T_boundary)/delta_nbr - qr_nbr +\n"
                    + "  (delta*rho*Cp + delta_nbr*rho_nbr*Cp_nbr)*\n  (T_boundary - T_old)/dt",
                    "kappaMethod fluidThermo; // 境界内側の熱伝導率を指定\n// 流体側の境界ならfluidThermo，個体側の境界ならsolidThermo\n"
                    + "thermalInertia false; // 境界付近の温度の時間的変化を考慮に入れるか\n"
                    + "// falseだとdt = ∞（定常）またはCp = 0に相当する．",
                    f"{openfoam_src}TurbulenceModels/compressible/turbulentFluidThermoModels/derivedFvPatchFields/"
                    + "turbulentTemperatureRadCoupledMixed",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_constantAlphaContactAngleOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "constantAlphaContactAngle",
                    "alphaに対して，気液界面での静的接触角theta0 [deg]を規定する．\n"
                    + "constant/transportPropertiesで表面張力sigma [N/m]を設定する必要がある．",
                    "theta0 30; // 静的接触角 [deg]\n"
                    + "limit gradient; // alphaが壁面上で0〜1に収まるように，alphaのこう配を制限する．\n"
                    + "// 他にnone, alpha, zeroGradientのオプションがある．\n"
                    + "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}transportModels/twoPhaseProperties/alphaContactAngle/constantAlphaContactAngle",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_cyclicOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "cyclic",
                    "周期境界\nconstant/polyMesh/boundaryで\nneighbourPatchを指定しないといけない．\n"
                    + "http://penguinitis.g1.xrea.com/study/OpenFOAM/cyclic/cyclic.html",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/constraint/cyclic",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_emptyOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "empty",
                    "1次元または2次元解析の時に，計算しない方向に垂直な面であることを示す．",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/constraint/empty",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_epsilonWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "epsilonWallFunction",
                    "epsilonの壁面境界条件",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/"
                    + "wallFunctions/epsilonWallFunctions/epsilonWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_externalWallHeatFluxTemperatureOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "externalWallHeatFluxTemperature",
                    "壁面からの熱伝達",
                    "mode flux;\n// flux→熱流束q | power→熱量Q | coefficient→熱伝達率h = q/(T - Ta)\n"
                    + "q uniform 100; // fluxの時に使用\n// Q 100; // powerの時に使用\n"
                    + "// h 10; // coefficientの時に使用\n// Ta 500; // 外部温度, coefficientの時に使用\n"
                    + "kappaMethod fluidThermo; // 境界内側の熱伝導率を指定\n// 流体側の境界ならfluidThermo，個体側の境界ならsolidThermo\n"
                    + "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/compressible/turbulentFluidThermoModels/derivedFvPatchFields/externalWallHeatFluxTemperature",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_fixedFluxPressureOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "fixedFluxPressure",
                    "速度境界条件を満足するようにp_rghを設定",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/fixedFluxPressure",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_fixedGradientyOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "fixedGradient",
                    "こう配をgradientで決めた値にする．",
                    "gradient uniform 1.2; // ベクトルの場合は(1.2 3.4 5.6)のように書く．",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/basic/fixedGradient",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_fixedValueOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "fixedValue",
                    "valueで決めた値に固定",
                    "value uniform 1.2; // ベクトルの場合は(1.2 3.4 5.6)のように書く．",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/basic/fixedValue",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_flowRateInletVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "flowRateInletVelocity",
                    "体積流量または質量流量で流入速度を設定し，\n境界に平行な方向の速度は0にする．",
                    "volumetricFlowRate 0.1; // 体積流量, massFlowRateとは併用できない．\n"
                    + "// massFlowRate 0.1; // 質量流量, volumetricFlowRateとは併用できない．\n"
                    + "// rhoInlet 1; // 密度, massFlowRateの場合に必要\n"
                    + "extrapolateProfile false;\n// true→内側と相似な速度分布で流入 | false→一様流入\n"
                    + "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/flowRateInletVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_freestreamPressureOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "freestreamPressure",
                    "pに対する自由流入出条件．freestreamVelocityと併用する．\n"
                    + "境界垂直方向と流速方向が完全に同じ向きで\n"
                    + "流入する時はzeroGradienに規定し，\n"
                    + "流出する時はfreestreamValueにする．\n"
                    + "完全に同じでないときは，これらの間を連続的に変化させたものを使う．",
                    "freestreamValue uniform 1.0e+05;",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/freestreamPressure",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_freestreamVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "freestreamVelocity",
                    "Uに対する自由流入出条件．freestreamPressureと併用する．\n"
                    + "境界垂直方向と流速方向が完全に同じ向きで\n"
                    + "流入する時はfreestreamValueに規定し，\n"
                    + "流出する時はzeroGradientにする．\n"
                    + "完全に同じでないときは，これらの間を連続的に変化させたものを使う．",
                    "freestreamValue uniform (100 0 0);",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/freestreamVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_greyDiffusiveRadiationViewFactorOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "greyDiffusiveRadiationViewFactor",
                    "形態係数を利用してふく射による熱流速を決定する．\n"
                    + "壁面は灰色体（ふく射率にはconstant/radiationPropertiesの中にある\nemissivityを利用？）とする．",
                    "qro uniform 0; // 外部から入るふく射による熱流束",
                    f"{openfoam_src}thermophysicalModels/radiation/derivedFvPatchFields/greyDiffusiveViewFactor",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_inletOutletOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "inletOutlet",
                    "計算領域内に流入する場合→inletValueで決めた値に設定\n計算領域外に流出する場合→zeroGradient",
                    "inletValue uniform 0; // ベクトルの場合は(1.2 3.4 5.6)のように書く．",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/inletOutlet",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_kqRWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "kqRWallFunction",
                    "高レイノルズ数型乱流モデルにおけるk, q, Rの壁面境界条件\nzeroGrdientのラッパー",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/"
                    + "wallFunctions/kqRWallFunctions/kqRWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_movingWallVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "movingWallVelocity",
                    "Uに使用\n移動壁面の場合のnoSlip条件，壁面が移動しなければnoSlipと同じ",
                    "value uniform (0 0 0); // 初期速度",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/movingWallVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_nutkRoughWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "nutkRoughWallFunction",
                    "荒い壁面に対するnutの境界条件\n"
                    + "nutkWallFunctionで使っている式に，\n壁面荒さ（凹凸の高さ）Ks，定数Csによる補正を加えている．\n"
                    + "https://dergipark.org.tr/en/download/article-file/202910",
                    "Ks uniform 0; // 単位はm，0だと滑面\nCs uniform 0.5; // 0.5 - 1.0，大きいほど荒さの影響大\n"
                    + "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/wallFunctions/"
                    + "nutWallFunctions/nutkRoughWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_nutkWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "nutkWallFunction",
                    "nutの壁面境界条件，標準的\n"
                    + "yPlus = C_mu^0.25*sqrt(k)*y/nuから格子中心のyPlusを求め，\n対数則領域内に格子中心があるかどうかを判断する．\n"
                    + "ある場合，対数速度分布から得られる壁面せん断応力\ntau_w = mu*kappa*yPlus/log(E*yPlus)*(u/y)\n"
                    + "になるように乱流粘性係数を設定する．\nhttps://www.slideshare.net/fumiyanozaki96/openfoam-36426892",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/wallFunctions/"
                    + "nutWallFunctions/nutkWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_nutUWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "nutUWallFunction",
                    "nutの壁面境界条件\n"
                    + "格子中心での速度u，壁からの距離y，対数速度分布から得られる関係\n"
                    + "yPlus*log(E*yPlus) = kappa*u*y/nuから格子中心のyPlusを求め，\n対数則領域内に格子中心があるかどうかを判断する．\n"
                    + "ある場合，対数速度分布から得られる壁面せん断応力\ntau_w = mu*kappa*yPlus/log(E*yPlus)*(u/y)\n"
                    + "になるように乱流粘性係数を設定する．\nhttps://www.slideshare.net/fumiyanozaki96/openfoam-36426892",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/wallFunctions/"
                    + "nutWallFunctions/nutUWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_noSlipOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "noSlip",
                    "U = (0 0 0)に規定",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/noSlip",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_omegaWallFunctionOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "omegaWallFunction",
                    "omegaの壁面境界条件",
                    "value $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/derivedFvPatchFields/wallFunctions/"
                    + "omegaWallFunctions/omegaWallFunction",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_outletInletOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "outletInlet",
                    "計算領域外に流出する場合→outletValueで決めた値に設定\n計算領域内に流入する場合→zeroGradient",
                    "outletValue uniform 0; // ベクトルの場合は(1.2 3.4 5.6)のように書く．",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/outletInlet",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_outletPhaseMeanVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "outletPhaseMeanVelocity",
                    "alphaで示す相の平均流出流速がUmeanになるように規定する．\n"
                    + "典型的な例としては，曳航水槽による船周りの流れシミュレーションで，\n入口と出口の水位が同じになるようにする場合に使う．",
                    "alpha alpha.water;\nUmean 1.2;",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/outletPhaseMeanVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_pressureInletOutletVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "pressureInletOutletVelocity",
                    "Uに使用\n計算領域内に流入する場合→垂直方向成分はこう配が0，\n接線方向成分はtangentialVelocityのうちの接線方向成分のみ\n"
                    + "計算領域外に流出する場合→全成分でこう配が0",
                    "tangentialVelocity uniform (0 0 0);\nvalue $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/pressureInletOutletVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_prghPressureOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "prghPressure",
                    "p_rghに使用\n設定したいpの値からp_rghを計算して設定する．\n対応するパッチのpにはcalculatedを使う．",
                    "rho rhok; // 計算で用いる密度の変数名，rhoまたはrhok\n// pの次元がPaの場合→rho，m^2/s^2にの場合→rhok\n"
                    + "p uniform 0; // 設定したいpの値",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/prghPressure",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_rotatingWallVelocityOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "rotatingWallVelocity",
                    "速度を回転物体表面の速度と一致させる",
                    "origin (0 0 0); // 回転中心\n"
                    + "axis (0 0 1); // 回転軸\n"
                    + "omega (0 0 1); // 右ねじが進む向きを正とした角速度 [rps]",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/rotatingWallVelocity",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_slipOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "slip",
                    "非粘性流れの壁面境界条件",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/slip",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_surfaceNormalFixedValueOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "surfaceNormalFixedValue",
                    "境界に垂直な方向の速度を外向きを正として設定し，平行方向の速度は0にする．",
                    "refValue uniform -10; // 垂直方向速度",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/surfaceNormalFixedValue",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_symmetryOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "symmetry",
                    "対称境界，境界が曲がっていても使える",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/constraint/symmetry",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_symmetryPlaneOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "symmetryPlane",
                    "対称境界，完全な平面にしか使えない",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/constraint/symmetryPlane",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_totalPressureOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "totalPressure",
                    "pまたはp_rghに使用\np0で決めた値が全圧（p_rghの場合は全圧 + rho*g*z）になるように設定",
                    "p0 uniform 0;",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/totalPressure",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_turbulentIntensityKineticEnergyInletOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "turbulentIntensityKineticEnergyInlet",
                    "計算領域内に流入する場合→k = 1.5*(intensity*局所速度)^2に規定\n計算領域外に流出する場合→zeroGradient",
                    "intensity 0.05;\nvalue $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/turbulentIntensityKineticEnergyInlet",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_turbulentMixingLengthDissipationRateInletOnMenuSelection(
        self, event
    ):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "turbulentMixingLengthDissipationRateInlet",
                    "計算領域内に流入する場合→epsilon = C_mu^0.75*k^1.5/混合距離, C_mu = 0.09に規定\n計算領域外に流出する場合→zeroGradient",
                    "mixingLength 0.001; // 混合距離，ふつうは0.07*管内径ぐらいの大きさ\nvalue $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/RAS/derivedFvPatchFields/"
                    + "turbulentMixingLengthDissipationRateInlet",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_turbulentMixingLengthFrequencyInletOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "turbulentMixingLengthFrequencyInlet",
                    "計算領域内に流入する場合→omega = k^0.5/(C_mu^0.25*混合距離), C_mu = 0.09に規定\n計算領域外に流出する場合→zeroGradient",
                    "mixingLength 0.001; // 混合距離，ふつうは0.07*管内径ぐらいの大きさ\nvalue $internalField; // 実際には使わないけど必要",
                    f"{openfoam_src}TurbulenceModels/turbulenceModels/RAS/derivedFvPatchFields/"
                    + "turbulentMixingLengthFrequencyInlet",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_variableHeightFlowRateOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "variableHeightFlowRate",
                    "alphaに使用\n"
                    + "alpha < lowerBoundの時→alpha = lowerBound，\n"
                    + "lowerBound < alpha < upperBoundの時→zeroGradient，\n"
                    + "upperBound < alpha の時→alpha = upperBound",
                    "lowerBound 0.0;\nupperBound 1.0;",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/derived/variableHeightFlowRate",
                ),
                indent="\t",
            )
        )

    def menuItem_OF_zeroGradientOnMenuSelection(self, event):
        self.textCtrl_edit.WriteText(
            openfoam_bc_template_string(
                (
                    "zeroGradient",
                    "こう配が0，境界での値 = セル中心での値にする．",
                    "",
                    f"{openfoam_src}finiteVolume/fields/fvPatchFields/basic/zeroGradient",
                ),
                indent="\t",
            )
        )

    def menuItem_updateOnMenuSelection(self, event):
        #        s = get_file_from_google_drive('1Rm9P1CIbn_YUuvpMYj39MSF7djuVnPPV')
        s = get_file_from_github_public(
            user="gitwamoto",
            repository="texteditwx",
            branch="main",
            file_path="texteditwx.py",
        )
        if s is None:
            with wx.MessageDialog(
                self,
                _("GitHubに接続できませんでした．後でやり直して下さい．"),
                _("接続エラー"),
                style=wx.ICON_ERROR,
            ) as md:
                md.ShowModal()
            return
        m = re.search(b"version\\s*=\\s*['\"]([0-9/ :APM]+)['\"]\n", s[0])
        if m is not None and time_str_a_is_newer_than_b(a=m[1].decode(s[1]), b=version):
            p = correct_file_name_in_unicode(
                os.path.realpath(decode_if_necessary(__file__))
            )
            with open(p, "wb") as f:
                f.write(s[0])
            pd = os.path.dirname(p)
            #            d = os.path.join(pd, 'locale', 'en', 'LC_MESSAGES')
            #            if not os.path.isdir(d):
            #                os.makedirs(d)
            #            s = get_file_from_github_public(user = 'gitwamoto', repository = 'texteditwx',
            #                branch = 'main', file_path = 'locale/en/LC_MESSAGES/messages.mo')
            #            if s is not None:
            #                with open(os.path.join(d, 'messages.mo'), 'wb') as f:
            #                    f.write(s[0])
            #            s = get_file_from_github_public(user = 'gitwamoto', repository = 'texteditwx',
            #                branch = 'main', file_path = 'locale/en/LC_MESSAGES/messages.po')
            #            if s is not None:
            #                with open(os.path.join(d, 'messages.po'), 'wb') as f:
            #                    f.write(s[0])
            #            s = get_file_from_github_public(user = 'gitwamoto', repository = 'texteditwx',
            #                branch = 'main', file_path = 'locale/messages.pot')
            #            if s is not None:
            #                with open(os.path.join(pd, 'locale', 'messages.pot'), 'wb') as f:
            #                    f.write(s[0])
            #            s = get_file_from_github_public(user = 'gitwamoto', repository = 'texteditwx',
            #                branch = 'main', file_path = 'README.md')
            #            if s is not None:
            #                with open(os.path.join(pd, 'README.md'), 'wb') as f:
            #                    f.write(s[0])
            if os.path.isfile(os.path.join(pd, "modules_needed.txt")):
                os.remove(os.path.join(pd, "modules_needed.txt"))
            with wx.MessageDialog(
                self,
                _("アップデートされました．再起動します．"),
                _("アップデート完了"),
                style=wx.ICON_INFORMATION,
            ) as md:
                md.ShowModal()
                os.execv(sys.executable, ["python", __file__])
        else:
            with wx.MessageDialog(
                self,
                _("アップデートの必要はありません．"),
                _("プログラムは最新です．"),
                style=wx.ICON_INFORMATION,
            ) as md:
                md.ShowModal()

    def menuItem_movieOnMenuSelection(self, event):
        webbrowser.open(url="https://youtu.be/2z8mbayskQU")


if __name__ == "__main__":
    # if __name__ == '__main__'下はグローバルスコープです。
    # そこで定義された変数は、すべてグローバル変数になるということです。
    if len(sys.argv) > 1 and sys.argv[1] == "-h":
        print(
            "Usage: {} <file_name>".format(
                os.path.basename(decode_if_necessary(sys.argv[0]))
            )
        )
        sys.exit()
    app = wx.App()
    frame_main = FrameMain(None)
    if len(sys.argv) > 1:
        frame_main.load_doc(sys.argv[1])
    frame_main.Show()
    app.MainLoop()
