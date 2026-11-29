FROM gcr.io/oss-fuzz-base/base-builder-python
COPY modules/aegisarchive $SRC/aegisarchive
WORKDIR $SRC/aegisarchive
COPY .clusterfuzzlite/build.sh $SRC/
