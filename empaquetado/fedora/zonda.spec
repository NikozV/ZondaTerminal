Name:           zonda
Version:        0.23.1
Release:        1%{?dist}
Summary:        Projects, terminals and coding agents in one window
License:        MIT
URL:            https://nikozv.github.io/ZondaTerminal/
Source0:        https://github.com/NikozV/ZondaTerminal/archive/refs/tags/v%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils
Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       python3-cairo
# Trae cairo-1.0.typelib, que GTK necesita desde Python: en Fedora 44 nadie más la pide y Zonda no abría
Requires:       gobject-introspection
Requires:       gtk3
Requires:       vte291
Requires:       librsvg2
Requires:       git-core
Requires:       hicolor-icon-theme
Recommends:     webkit2gtk4.1
Recommends:     python3-pygments
Recommends:     python3-configobj

%description
Zonda keeps each project with its terminals and its coding agent (Claude Code,
Codex, Gemini CLI or OpenCode) in a single window, and brings everything back
as you left it. The interface is in English and Spanish.

%prep
%autosetup -n ZondaTerminal-%{version}

%build

%install
bash empaquetado/instalar_sistema.sh %{buildroot} dnf
%py_byte_compile %{python3} %{buildroot}%{_datadir}/zonda

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/ar.zonda.Terminal.desktop

%files
%license LICENSE
%{_bindir}/zonda
%{_bindir}/zt
%{_datadir}/zonda/
%{_datadir}/applications/ar.zonda.Terminal.desktop
%{_datadir}/icons/hicolor/scalable/apps/ar.zonda.Terminal.svg

%changelog
* Wed Dec 30 2026 NikozV <NikozV@users.noreply.github.com> - 0.23.1-1
- Security: Vault notes that are links to files outside the vault are not opened

* Wed Dec 30 2026 NikozV <NikozV@users.noreply.github.com> - 0.23.0-2
- Require gobject-introspection: without it, Zonda did not open on Fedora 44

* Wed Dec 30 2026 NikozV <NikozV@users.noreply.github.com> - 0.23.0-1
- Release notes: https://github.com/NikozV/ZondaTerminal/blob/main/src/zonda/novedades.en.md
