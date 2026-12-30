# DM-VIO (von Stumberg & Cremers, RA-L 2022), built as its README says: GTSAM 4.2a6, Pangolin v0.6,
# then dmvio_dataset. GTSAM without TBB, as in the image used for the report.
#   docker build -t vamr/dmvio eval/report/dmvio
FROM ubuntu:20.04
ARG JOBS=4
ARG DMVIO_COMMIT=e306328098e08facbec1bfd45d22e19c77a3ccad
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git ca-certificates \
    libsuitesparse-dev libeigen3-dev libboost-all-dev libyaml-cpp-dev libtbb-dev libopencv-dev \
    libgl1-mesa-dev libglew-dev pkg-config libegl1-mesa-dev libwayland-dev libxkbcommon-dev wayland-protocols \
    libpython3-dev && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/borglab/gtsam.git /opt/gtsam && cd /opt/gtsam && git checkout 4.2a6 \
 && mkdir build && cd build \
 && cmake -DGTSAM_POSE3_EXPMAP=ON -DGTSAM_ROT3_EXPMAP=ON -DGTSAM_USE_SYSTEM_EIGEN=ON \
          -DGTSAM_BUILD_WITH_MARCH_NATIVE=OFF -DGTSAM_WITH_TBB=OFF \
          -DGTSAM_BUILD_TESTS=OFF -DGTSAM_BUILD_EXAMPLES_ALWAYS=OFF -DCMAKE_BUILD_TYPE=Release .. \
 && make -j$JOBS && make install && rm -rf /opt/gtsam/build
RUN git clone https://github.com/stevenlovegrove/Pangolin.git /opt/Pangolin && cd /opt/Pangolin && git checkout v0.6 \
 && mkdir build && cd build \
 && cmake -DCMAKE_BUILD_TYPE=Release -DBUILD_EXAMPLES=OFF -DBUILD_TESTS=OFF .. \
 && cmake --build . -j$JOBS && make install
RUN git clone https://github.com/lukasvst/dm-vio.git /opt/dm-vio && cd /opt/dm-vio && git checkout $DMVIO_COMMIT \
 && mkdir build && cd build && cmake -DCMAKE_BUILD_TYPE=Release .. && make -j$JOBS && ldconfig
WORKDIR /opt/dm-vio
