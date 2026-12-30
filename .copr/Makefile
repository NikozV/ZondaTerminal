# Cómo arma COPR el paquete de Fedora (https://copr.fedorainfracloud.org): baja el código del tag que dice el .spec.
# Lo llama él, con outdir y spec; ver empaquetado/LEEME.md.
srpm:
	dnf -y install rpm-build rpmdevtools
	spectool -g -C "$(outdir)" "$(spec)"
	rpmbuild -bs --define "_sourcedir $(outdir)" --define "_srcrpmdir $(outdir)" "$(spec)"
